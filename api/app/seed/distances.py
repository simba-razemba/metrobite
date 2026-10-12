"""Precompute walking distance between food spots and subway stations."""

from __future__ import annotations

import math
from typing import Any

EARTH_RADIUS_METERS = 6_371_000
# Average casual walking speed, used to turn distance into a walk estimate.
WALK_METERS_PER_MINUTE = 80

# Spots farther than this from every station are not worth linking;
# keeps the join table small and queries fast.
MAX_LINK_METERS = 1200


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_METERS * math.asin(math.sqrt(a))


def walk_minutes(meters: float) -> float:
    return meters / WALK_METERS_PER_MINUTE


def compute_spot_station_links(
    spots: list[dict[str, Any]],
    stations: list[dict[str, Any]],
    max_meters: float = MAX_LINK_METERS,
) -> list[dict[str, Any]]:
    """Return one link row per (spot, station) pair within max_meters."""
    links: list[dict[str, Any]] = []
    for spot in spots:
        if spot.get("latitude") is None or spot.get("longitude") is None:
            continue
        for station in stations:
            meters = haversine_meters(
                spot["latitude"],
                spot["longitude"],
                station["latitude"],
                station["longitude"],
            )
            if meters <= max_meters:
                links.append(
                    {
                        "spot_id": spot["id"],
                        "station_id": station["id"],
                        "meters": meters,
                        "walk_minutes": walk_minutes(meters),
                    }
                )
    return links
