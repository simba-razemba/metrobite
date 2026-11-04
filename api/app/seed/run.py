"""Seed pipeline entrypoint: NYC Open Data -> MetroBite database.

MetroBite is Manhattan-only: both source fetchers already filter to
Manhattan (see app/seed/dohmh_food_spots.py, app/seed/mta_stations.py),
so nothing non-Manhattan should reach the database from a fresh run. Rows
seeded before the Manhattan-only decision are cleaned up separately (see
HANDOFF.md) -- this pipeline only upserts, it never deletes stale rows
that have since dropped out of the source data.

Usage:
    uv run python -m app.seed.run

Requires DATABASE_URL in the environment (see .env.example). Safe to
rerun: stations and spots are upserted by natural key, and the
spot<->station distance table is fully recomputed each run.
"""

from __future__ import annotations

import os
import sys

import httpx
import psycopg

from app.seed import db
from app.seed.dohmh_food_spots import fetch_latest_inspections, transform_spot
from app.seed.distances import compute_spot_station_links
from app.seed.mta_stations import fetch_stations, transform_station


def main() -> None:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("DATABASE_URL is not set; see api/.env.example", file=sys.stderr)
        raise SystemExit(1)

    with httpx.Client(timeout=60.0) as client:
        print("Fetching subway stations...")
        raw_stations = fetch_stations(client)
        stations = [s for r in raw_stations if (s := transform_station(r))]
        print(f"  {len(stations)}/{len(raw_stations)} stations usable")

        print("Fetching DOHMH restaurant inspections (this pages through ~140k rows)...")
        spots: list[dict] = []
        seen = 0
        for raw in fetch_latest_inspections(client):
            seen += 1
            spot = transform_spot(raw)
            if spot:
                spots.append(spot)
        print(f"  {len(spots)}/{seen} restaurants usable (grade + in-NYC coordinates)")

    with psycopg.connect(database_url, autocommit=False) as conn:
        print("Upserting stations...")
        station_ids = db.upsert_stations(conn, stations)
        for station in stations:
            station["id"] = station_ids[station["gtfs_stop_id"]]

        print("Upserting food spots...")
        spot_ids = db.upsert_spots(conn, spots)
        for spot in spots:
            spot["id"] = spot_ids[spot["dohmh_camis"]]

        print("Computing spot<->station walking distances...")
        links = compute_spot_station_links(spots, stations)
        print(f"  {len(links)} links within walking range")
        db.replace_spot_station_links(conn, links)

        conn.commit()

    print("Seed complete.")


if __name__ == "__main__":
    main()
