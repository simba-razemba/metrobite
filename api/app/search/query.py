"""Database-backed search: resolve a station name, then find and rank
nearby food spots matching the given filters.
"""

from __future__ import annotations

import psycopg

from app.search.scoring import rank_spots

MAX_RESULTS = 25


def find_station(conn: psycopg.Connection, station_query: str) -> dict | None:
    """Best-effort match of free text to a subway station by name."""
    with conn.cursor() as cur:
        cur.execute(
            """
            select id, name, latitude, longitude
            from public.subway_stations
            where name ilike %(pattern)s
            order by length(name) asc
            limit 1
            """,
            {"pattern": f"%{station_query}%"},
        )
        row = cur.fetchone()
        if row is None:
            return None
        return {"id": str(row[0]), "name": row[1], "latitude": row[2], "longitude": row[3]}


def search_near_station(
    conn: psycopg.Connection,
    *,
    station_id: str,
    max_price_cents: int | None = None,
    cuisine: str | None = None,
    dietary_tags: list[str] | None = None,
) -> list[dict]:
    """Find active food spots linked to a station, filtered and ranked.

    Spots with an unknown price are excluded when max_price_cents is set --
    we can't confirm a spot is "under $10" if we don't know its price.
    """
    conditions = ["fs.status = 'active'", "ssd.station_id = %(station_id)s"]
    params: dict = {"station_id": station_id}

    if max_price_cents is not None:
        conditions.append("fs.typical_meal_price_cents is not null")
        conditions.append("fs.typical_meal_price_cents <= %(max_price_cents)s")
        params["max_price_cents"] = max_price_cents

    if cuisine:
        conditions.append("fs.cuisine ilike %(cuisine)s")
        params["cuisine"] = f"%{cuisine}%"

    if dietary_tags:
        conditions.append("fs.dietary_tags @> %(dietary_tags)s")
        params["dietary_tags"] = dietary_tags

    where_clause = " and ".join(conditions)

    with conn.cursor() as cur:
        cur.execute(
            f"""
            select
                fs.id,
                fs.name,
                fs.cuisine,
                fs.address,
                fs.latitude,
                fs.longitude,
                ssd.walk_minutes,
                fs.typical_meal_price_cents,
                fs.health_grade,
                (select count(*) from public.favorites fav where fav.spot_id = fs.id) as favorites_count
            from public.food_spots fs
            join public.spot_station_distances ssd on ssd.spot_id = fs.id
            where {where_clause}
            order by ssd.walk_minutes asc
            limit {MAX_RESULTS * 4}
            """,
            params,
        )
        rows = cur.fetchall()

    spots_by_id = {}
    candidates = []
    for row in rows:
        spot_id = str(row[0])
        spots_by_id[spot_id] = {
            "id": spot_id,
            "name": row[1],
            "cuisine": row[2],
            "address": row[3],
            "latitude": row[4],
            "longitude": row[5],
            "typical_meal_price_cents": row[7],
            "health_grade": row[8],
        }
        candidates.append(
            {
                "spot_id": spot_id,
                "walk_minutes": row[6],
                "price_cents": row[7],
                "health_grade": row[8],
                "favorites_count": row[9],
            }
        )

    ranked = rank_spots(candidates)[:MAX_RESULTS]
    return [
        {
            **spots_by_id[r.spot_id],
            "score": r.score,
            "reason": r.reason,
        }
        for r in ranked
    ]
