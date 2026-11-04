"""Fetch and transform DOHMH restaurant inspection data from NYC Open Data.

Source: https://data.cityofnewyork.us/resource/43nn-pn8j.json. The dataset
has one row per violation per inspection (~297k rows for ~27k distinct
restaurants), so we page through rows ordered by camis + inspection_date
descending and keep only the first (most recent) row per camis.

MetroBite is Manhattan-only (team decision), so we filter to boro =
'Manhattan' server-side via the Socrata $where clause rather than pulling
all five boroughs and discarding most of them client-side.

DOHMH carries no price information, so every transformed spot starts with
price_source="unknown"; prices are filled in later from the hand-checked
spot list.
"""

from __future__ import annotations

from typing import Any, Iterator

import httpx

INSPECTIONS_URL = "https://data.cityofnewyork.us/resource/43nn-pn8j.json"

PAGE_SIZE = 50000

# A bounding box tight around Manhattan, as a sanity check on top of the
# boro filter below -- catches the rare bad geocode that has boro =
# 'Manhattan' but coordinates nowhere near it.
NYC_LAT_RANGE = (40.68, 40.88)
NYC_LON_RANGE = (-74.03, -73.90)

_WHERE = (
    "grade IS NOT NULL AND latitude IS NOT NULL AND latitude != '0' "
    "AND boro = 'Manhattan'"
)
_ORDER = "camis, inspection_date DESC"


def fetch_latest_inspections(client: httpx.Client) -> Iterator[dict[str, Any]]:
    """Yield one raw row per restaurant: its most recent graded inspection."""
    seen_camis: set[str] = set()
    offset = 0
    while True:
        response = client.get(
            INSPECTIONS_URL,
            params={
                "$where": _WHERE,
                "$order": _ORDER,
                "$limit": PAGE_SIZE,
                "$offset": offset,
            },
        )
        response.raise_for_status()
        page = response.json()
        if not page:
            return

        for row in page:
            camis = row.get("camis")
            if not camis or camis in seen_camis:
                continue
            seen_camis.add(camis)
            yield row

        offset += PAGE_SIZE


def transform_spot(raw: dict[str, Any]) -> dict[str, Any] | None:
    """Map one raw DOHMH row to a food_spots insert row.

    Returns None if the row is missing fields we require or the
    coordinates fall outside the NYC bounding box.
    """
    camis = raw.get("camis")
    dba = raw.get("dba")
    lat_raw = raw.get("latitude")
    lon_raw = raw.get("longitude")
    if not camis or not dba or lat_raw is None or lon_raw is None:
        return None

    try:
        lat = float(lat_raw)
        lon = float(lon_raw)
    except ValueError:
        return None

    if not (NYC_LAT_RANGE[0] <= lat <= NYC_LAT_RANGE[1]):
        return None
    if not (NYC_LON_RANGE[0] <= lon <= NYC_LON_RANGE[1]):
        return None

    building = raw.get("building", "") or ""
    street = raw.get("street", "") or ""
    address = f"{building} {street}".strip()

    return {
        "dohmh_camis": camis,
        "name": dba.strip(),
        "cuisine": raw.get("cuisine_description"),
        "typical_meal_price_cents": None,
        "price_source": "unknown",
        "address": address or None,
        "latitude": lat,
        "longitude": lon,
        "health_grade": raw.get("grade"),
        "dietary_tags": [],
        "hours": None,
        "status": "active",
    }
