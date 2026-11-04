"""Fetch and transform MTA subway station data from NYC Open Data.

Source: https://data.ny.gov/resource/39hk-dx4f.json (MTA Subway Stations).
One row per platform (gtfs_stop_id); ~496 rows total, small enough to
fetch in a single page.

MetroBite is Manhattan-only (team decision): the dataset's `borough` field
uses single/double-letter codes (M, Bx, Bk, Q, SI), so transform_station
drops every row whose borough isn't "M".
"""

from __future__ import annotations

from typing import Any

import httpx

STATIONS_URL = "https://data.ny.gov/resource/39hk-dx4f.json"

MANHATTAN_BOROUGH_CODE = "M"


def fetch_stations(client: httpx.Client) -> list[dict[str, Any]]:
    response = client.get(STATIONS_URL, params={"$limit": 1000})
    response.raise_for_status()
    return response.json()


def transform_station(raw: dict[str, Any]) -> dict[str, Any] | None:
    """Map one raw Socrata row to a subway_stations insert row.

    Returns None if the row is missing fields we require, or if it's
    outside Manhattan.
    """
    gtfs_stop_id = raw.get("gtfs_stop_id")
    stop_name = raw.get("stop_name")
    lat = raw.get("gtfs_latitude")
    lon = raw.get("gtfs_longitude")
    if not gtfs_stop_id or not stop_name or lat is None or lon is None:
        return None
    if raw.get("borough") != MANHATTAN_BOROUGH_CODE:
        return None

    routes = raw.get("daytime_routes", "") or ""
    lines = routes.split()

    return {
        "gtfs_stop_id": gtfs_stop_id,
        "complex_id": raw.get("complex_id"),
        "name": stop_name,
        "lines": lines,
        "borough": raw.get("borough"),
        "latitude": float(lat),
        "longitude": float(lon),
    }
