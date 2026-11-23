"""How many MetroBite spots does OpenStreetMap have opening hours for?

A read-only check, run before deciding whether to import hours from
OpenStreetMap (OSM). It downloads:
  * every named food place in Manhattan from OSM (via the Overpass API),
  * every Manhattan spot from the NYC health inspection data MetroBite is
    built from (the same source as app.seed.dohmh_food_spots),
then pairs them up when the names are similar and the two are within
MAX_METERS of each other, and prints the coverage. It never touches the
database and costs nothing.

Usage (from the api/ folder):
    uv run python -m app.seed.osm_hours_coverage

Options --osm-file / --dohmh-file reuse files saved by a previous run
(--save-dir) instead of downloading again.

OSM data is (c) OpenStreetMap contributors, available under the ODbL.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

# The main public Overpass server, then public mirrors to fall back on when
# it's overloaded (it often answers 502/504 under load).
OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
OVERPASS_QUERY = """
[out:json][timeout:180];
area["name"="Manhattan"]["boundary"="administrative"]["admin_level"="7"]->.m;
(
  nwr["amenity"~"^(restaurant|fast_food|cafe|food_court|ice_cream|bar|pub|biergarten)$"](area.m);
  nwr["shop"~"^(bakery|deli|convenience|pastry|coffee|confectionery|chocolate|tea|beverages)$"](area.m);
);
out center tags;
"""
DOHMH_URL = (
    "https://data.cityofnewyork.us/resource/43nn-pn8j.json?"
    + urllib.parse.urlencode(
        {
            "$select": "camis,dba,cuisine_description,latitude,longitude",
            "$where": "boro='Manhattan' AND latitude IS NOT NULL",
            "$group": "camis,dba,cuisine_description,latitude,longitude",
            "$limit": "50000",
        }
    )
)
USER_AGENT = "MetroBite opening-hours coverage check (student project)"

MAX_METERS = 80
STOP_WORDS = {"THE", "AND", "INC", "LLC", "CORP", "CO", "NYC", "NY", "RESTAURANT", "CAFE", "BAR"}
# Words many unrelated businesses share; they can't be the only thing two names have in common.
GENERIC_WORDS = {
    "PIZZA", "PIZZERIA", "COFFEE", "TEA", "DELI", "GRILL", "KITCHEN", "BAKERY", "FOOD", "FOODS",
    "SUSHI", "RAMEN", "NOODLE", "NOODLES", "TACO", "TACOS", "TAQUERIA", "BURGER", "BURGERS",
    "CHICKEN", "HALAL", "GYRO", "BAGEL", "BAGELS", "BAKE", "SHOP", "HOUSE", "EXPRESS", "MARKET",
    "GOURMET", "CUISINE", "BISTRO", "DINER", "TAVERN", "PUB", "LOUNGE", "WINE", "JUICE", "BAR",
    "THAI", "CHINESE", "INDIAN", "MEXICAN", "ITALIAN", "JAPANESE", "KOREAN", "FRENCH", "GREEK",
    "NEW", "YORK", "GOLDEN", "BEST", "FRESH", "ORIGINAL", "FAMOUS", "LITTLE", "BIG", "GRAND",
}


def _download(url: str, data: bytes | None = None) -> bytes:
    request = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=240) as response:
        return response.read()


def load_osm(path: Path | None, save_dir: Path | None) -> list[dict]:
    if path:
        raw = path.read_bytes()
    else:
        print("Downloading Manhattan food places from OpenStreetMap (can take a minute)...")
        body = urllib.parse.urlencode({"data": OVERPASS_QUERY}).encode()
        raw = None
        for url in OVERPASS_URLS:
            try:
                raw = _download(url, body)
                break
            except OSError as exc:
                host = urllib.parse.urlparse(url).hostname
                print(f"  {host} didn't answer ({exc}); trying the next server...")
        if raw is None:
            raise OSError("every OpenStreetMap server was busy")
        if save_dir:
            (save_dir / "osm_manhattan_food.json").write_bytes(raw)
    places = []
    for element in json.loads(raw)["elements"]:
        tags = element.get("tags", {})
        lat = element.get("lat") or element.get("center", {}).get("lat")
        lon = element.get("lon") or element.get("center", {}).get("lon")
        if tags.get("name") and lat and lon:
            places.append({"name": tags["name"], "lat": lat, "lon": lon, "hours": tags.get("opening_hours")})
    return places


def load_spots(path: Path | None, save_dir: Path | None) -> list[dict]:
    if path:
        raw = path.read_bytes()
    else:
        print("Downloading Manhattan spots from NYC Open Data...")
        raw = _download(DOHMH_URL)
        if save_dir:
            (save_dir / "dohmh_manhattan_spots.json").write_bytes(raw)
    spots = {}
    for row in json.loads(raw):
        try:
            lat, lon = float(row["latitude"]), float(row["longitude"])
        except (KeyError, TypeError, ValueError):
            continue
        if row.get("dba") and lat and lon:
            spots[row["camis"]] = {"name": row["dba"], "cuisine": row.get("cuisine_description"), "lat": lat, "lon": lon}
    return list(spots.values())


def _tokens(name: str) -> set[str]:
    words = re.sub(r"[^A-Z0-9 ]", " ", name.upper().replace("&", " AND ").replace("'", "")).split()
    return {w for w in words if w not in STOP_WORDS and len(w) > 1}


def _squash(name: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", name.upper().replace("&", "AND"))


def similar_names(a: str, b: str) -> bool:
    """Same business name, allowing for punctuation, "&"/"and" and filler words
    like "The" or "Restaurant" -- but not one name merely containing the other
    ("Palma" is not "Aperitivo Di Palma")."""
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return bool(_squash(a)) and _squash(a) == _squash(b)
    if "".join(sorted(ta)) == "".join(sorted(tb)):
        return True
    # A shared word has to be distinctive: "Pizza Hut" and "Joe's Pizza" only
    # share "PIZZA", which says nothing about being the same business.
    if not (ta & tb) - GENERIC_WORDS:
        return False
    # Most of the words in the longer name must appear in the shorter one too.
    return len(ta & tb) / max(len(ta), len(tb)) >= 0.5


def meters_apart(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    return 111_320.0 * math.hypot(lat1 - lat2, (lon1 - lon2) * math.cos(math.radians(lat1)))


def match(spots: list[dict], places: list[dict]) -> list[tuple[dict, dict | None]]:
    """Pair each spot with the nearest OSM place that has a similar name."""
    grid: dict[tuple[int, int], list[dict]] = defaultdict(list)
    for place in places:  # ~110 m cells
        grid[(int(place["lat"] * 1000), int(place["lon"] * 1000))].append(place)
    pairs = []
    for spot in spots:
        cx, cy = int(spot["lat"] * 1000), int(spot["lon"] * 1000)
        best: tuple[float, dict] | None = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for place in grid[(cx + dx, cy + dy)]:
                    distance = meters_apart(spot["lat"], spot["lon"], place["lat"], place["lon"])
                    if distance <= MAX_METERS and similar_names(spot["name"], place["name"]):
                        if best is None or distance < best[0]:
                            best = (distance, place)
        pairs.append((spot, best[1] if best else None))
    return pairs


def report(spots: list[dict], places: list[dict], pairs: list[tuple[dict, dict | None]]) -> None:
    total = len(spots)
    matched = [(s, p) for s, p in pairs if p]
    with_hours = [(s, p) for s, p in matched if p["hours"]]
    print()
    print(f"OpenStreetMap food places in Manhattan: {len(places):,} "
          f"({sum(1 for p in places if p['hours']):,} with opening hours)")
    print(f"MetroBite spots (city data):            {total:,}")
    print(f"  matched to an OpenStreetMap place:    {len(matched):,} ({len(matched) / total:.0%})")
    print(f"  ...and OpenStreetMap has its hours:   {len(with_hours):,} ({len(with_hours) / total:.0%})")

    totals = Counter(s["cuisine"] or "(none)" for s in spots)
    hours_by_cuisine = Counter(s["cuisine"] or "(none)" for s, _ in with_hours)
    print("\nHours coverage for the biggest cuisines:")
    for cuisine, count in totals.most_common(12):
        print(f"  {cuisine[:32]:32} {hours_by_cuisine[cuisine]:5,} / {count:5,}  "
              f"({hours_by_cuisine[cuisine] / count:.0%})")

    print("\nExample matches (city name -> OpenStreetMap name: hours):")
    for spot, place in with_hours[:: max(1, len(with_hours) // 8)][:8]:
        print(f"  {spot['name'][:30]:30} -> {place['name'][:30]}: {place['hours'][:60]}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--osm-file", type=Path, help="use a saved OpenStreetMap download")
    parser.add_argument("--dohmh-file", type=Path, help="use a saved NYC Open Data download")
    parser.add_argument("--save-dir", type=Path, help="keep the downloads here for reruns")
    args = parser.parse_args()
    if args.save_dir:
        args.save_dir.mkdir(parents=True, exist_ok=True)
    try:
        places = load_osm(args.osm_file, args.save_dir)
        spots = load_spots(args.dohmh_file, args.save_dir)
    except OSError as exc:
        print(f"Download failed: {exc}. OpenStreetMap's server is sometimes busy; "
              "wait a minute and run it again.", file=sys.stderr)
        return 1
    report(spots, places, match(spots, places))
    return 0


if __name__ == "__main__":
    sys.exit(main())
