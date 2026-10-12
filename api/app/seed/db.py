"""Bulk upsert helpers for the seed pipeline, using a direct Postgres
connection (DATABASE_URL) rather than the Supabase REST API, since we're
writing tens of thousands of rows at once.
"""

from __future__ import annotations

from typing import Any

import psycopg


def upsert_stations(
    conn: psycopg.Connection, stations: list[dict[str, Any]]
) -> dict[str, str]:
    """Insert/update stations; return {gtfs_stop_id: id}."""
    result: dict[str, str] = {}
    with conn.cursor() as cur:
        for station in stations:
            cur.execute(
                """
                insert into public.subway_stations
                    (gtfs_stop_id, complex_id, name, lines, borough, latitude, longitude)
                values (%(gtfs_stop_id)s, %(complex_id)s, %(name)s, %(lines)s,
                        %(borough)s, %(latitude)s, %(longitude)s)
                on conflict (gtfs_stop_id) do update set
                    complex_id = excluded.complex_id,
                    name = excluded.name,
                    lines = excluded.lines,
                    borough = excluded.borough,
                    latitude = excluded.latitude,
                    longitude = excluded.longitude
                returning id, gtfs_stop_id
                """,
                station,
            )
            row = cur.fetchone()
            result[row[1]] = str(row[0])
    return result


def upsert_spots(conn: psycopg.Connection, spots: list[dict[str, Any]]) -> dict[str, str]:
    """Insert/update food spots keyed by DOHMH camis; return {camis: id}.

    Price fields are only set on insert, never overwritten on conflict,
    so a later hand-checked price update isn't clobbered by a re-run of
    the DOHMH import.
    """
    result: dict[str, str] = {}
    with conn.cursor() as cur:
        for spot in spots:
            cur.execute(
                """
                insert into public.food_spots
                    (dohmh_camis, name, cuisine, typical_meal_price_cents,
                     price_source, address, latitude, longitude, health_grade,
                     dietary_tags, hours, status)
                values (%(dohmh_camis)s, %(name)s, %(cuisine)s,
                        %(typical_meal_price_cents)s, %(price_source)s,
                        %(address)s, %(latitude)s, %(longitude)s,
                        %(health_grade)s, %(dietary_tags)s, %(hours)s,
                        %(status)s)
                on conflict (dohmh_camis) do update set
                    name = excluded.name,
                    cuisine = excluded.cuisine,
                    address = excluded.address,
                    latitude = excluded.latitude,
                    longitude = excluded.longitude,
                    health_grade = excluded.health_grade,
                    status = excluded.status,
                    updated_at = now()
                returning id, dohmh_camis
                """,
                spot,
            )
            row = cur.fetchone()
            result[row[1]] = str(row[0])
    return result


def replace_spot_station_links(
    conn: psycopg.Connection, links: list[dict[str, Any]]
) -> None:
    """Recompute the full spot<->station distance table from scratch.

    Safe to rerun: distances are derived data, not user data, so a full
    truncate-and-reload is simpler than a diff-based upsert.
    """
    with conn.cursor() as cur:
        cur.execute("truncate table public.spot_station_distances")
        if links:
            cur.executemany(
                """
                insert into public.spot_station_distances
                    (spot_id, station_id, meters, walk_minutes)
                values (%(spot_id)s, %(station_id)s, %(meters)s, %(walk_minutes)s)
                """,
                links,
            )
