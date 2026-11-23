"""Import opening hours from OpenStreetMap into food_spots.hours.

Matches each active spot in the database to an OpenStreetMap (OSM) food
place the same way app.seed.osm_hours_coverage does (similar name, within
80 m), and stores the OSM opening_hours of matched spots. By default it only
previews what would change; pass --apply to write.

Safe to rerun to refresh hours: it only (re)writes hours that came from OSM,
and never touches hours from any other source.

Usage (from the api/ folder):
    uv run python -m app.seed.osm_hours_import                  # preview
    uv run python -m app.seed.osm_hours_import --apply          # write
Add --osm-file research/osm/osm_manhattan_food.json to reuse the download
saved by the coverage check instead of downloading again.

DATABASE_URL is read from the environment, falling back to api/.env and then
api/.env.production (the hosted database).

OSM data is (c) OpenStreetMap contributors, available under the ODbL; the
website credits it in its footer.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from app.search.hours import hours_record
from app.seed.osm_hours_coverage import load_osm, match

API_DIR = Path(__file__).resolve().parents[2]


def load_database_url() -> str | None:
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    url = None
    for name in (".env", ".env.production"):  # .env.production wins
        path = API_DIR / name
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and key.strip() == "DATABASE_URL" and value.strip():
                url = value.strip().strip('"').strip("'")
    return url


def load_db_spots(conn: psycopg.Connection) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute(
            """
            select id, name, cuisine, latitude, longitude, hours
            from public.food_spots
            where status = 'active' and latitude is not null and longitude is not null
            """
        )
        return [
            {"id": r[0], "name": r[1], "cuisine": r[2], "lat": r[3], "lon": r[4], "hours": r[5]}
            for r in cur.fetchall()
        ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="write the hours (default: preview only)")
    parser.add_argument("--osm-file", type=Path, help="use a saved OpenStreetMap download")
    parser.add_argument("--save-dir", type=Path, help="keep the OpenStreetMap download here")
    args = parser.parse_args()

    database_url = load_database_url()
    if not database_url:
        print("DATABASE_URL is not set (or in api/.env / api/.env.production)", file=sys.stderr)
        return 1
    if args.save_dir:
        args.save_dir.mkdir(parents=True, exist_ok=True)
    try:
        places = load_osm(args.osm_file, args.save_dir)
    except OSError as exc:
        print(f"Download failed: {exc}. Wait a few minutes and run it again.", file=sys.stderr)
        return 1

    today = date.today().isoformat()
    with psycopg.connect(database_url) as conn:
        spots = load_db_spots(conn)
        updates: list[tuple[Jsonb, object]] = []
        counts: Counter[str] = Counter()
        unparsed_examples: list[str] = []
        for spot, place in match(spots, places):
            if place is None:
                continue
            counts["matched"] += 1
            if not place["hours"]:
                continue
            counts["osm has hours"] += 1
            existing = spot["hours"]
            if existing and existing.get("source") != "osm":
                counts["kept (hours from another source)"] += 1
                continue
            record = hours_record(place["hours"], today)
            if record["weekly"] is None:
                counts["hours in a format we don't read yet"] += 1
                if len(unparsed_examples) < 6:
                    unparsed_examples.append(f"{spot['name'][:30]}: {place['hours'][:60]}")
            if existing and existing.get("raw") == record["raw"]:
                counts["unchanged"] += 1
                continue
            counts["updated" if existing else "new"] += 1
            updates.append((Jsonb(record), spot["id"]))

        print(f"\nSpots in the database:                 {len(spots):,}")
        for label in ("matched", "osm has hours", "new", "updated", "unchanged",
                      "kept (hours from another source)", "hours in a format we don't read yet"):
            print(f"  {label + ':':37} {counts[label]:,}")
        if unparsed_examples:
            print("\nExamples stored but not shown on the site (format not read yet):")
            for line in unparsed_examples:
                print(f"  {line}")

        if not args.apply:
            print(f"\nPreview only: nothing was written. Run again with --apply to save {len(updates):,} spots' hours.")
            return 0
        with conn.cursor() as cur:
            cur.executemany("update public.food_spots set hours = %s, updated_at = now() where id = %s", updates)
        conn.commit()
        print(f"\nSaved hours for {len(updates):,} spots.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
