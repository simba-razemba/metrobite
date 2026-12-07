"""Database-backed search: resolve a station name, then find and rank
nearby food spots matching the given filters.
"""

from __future__ import annotations

import psycopg

from app.search.hours import is_open_late, now_in_new_york, open_status
from app.search.scoring import rank_spots

MAX_RESULTS = 25

# How results can be ordered: "best" is the combined ranking (distance,
# price, health grade, popularity); the others sort the same nearby
# candidates by a single thing.
SORT_OPTIONS = ("best", "distance", "price")

# Below this pg_trgm similarity, a fuzzy match is more likely noise than
# signal -- picked from manually checking real station names against both
# real queries ("Union Square" -> "14 St-Union Sq" scores ~0.42) and
# nonsense ones. 0.25 looked safe until a query that merely contains the
# generic word "Station" scored exactly 0.25 against "34 St-Penn
# Station" with no real relation to it; 0.3 keeps every real fuzzy case
# found so far (all >= 0.33) while excluding that one.
FUZZY_MATCH_THRESHOLD = 0.3


def find_station(conn: psycopg.Connection, station_query: str) -> dict | None:
    """Best-effort match of free text to a subway station by name.

    Tries an exact substring match first (handles a query that's already
    using the MTA's own naming, e.g. "Union Sq" or "34 St-Penn Station").
    Falls back to trigram similarity when that finds nothing -- the MTA's
    real names often don't literally contain what a student naturally
    types ("Union Square" has no substring match against "14 St-Union
    Sq"), but share enough letter-sequences for similarity() to find it.
    """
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
            cur.execute(
                """
                select id, name, latitude, longitude, similarity(name, %(query)s) as sim
                from public.subway_stations
                where similarity(name, %(query)s) >= %(threshold)s
                order by sim desc
                limit 1
                """,
                {"query": station_query, "threshold": FUZZY_MATCH_THRESHOLD},
            )
            row = cur.fetchone()

        if row is None:
            return None
        return {"id": str(row[0]), "name": row[1], "latitude": row[2], "longitude": row[3]}


# Farther than this from every station, "your nearest station" stops being
# useful (and usually means the student is outside the city).
NEAREST_STATION_MAX_METERS = 3000

# Metres per degree of latitude; longitude degrees shrink by cos(latitude).
_METERS_PER_DEGREE = 111_320.0


def find_nearest_station(
    conn: psycopg.Connection, latitude: float, longitude: float
) -> dict | None:
    """The subway station closest to a point, with its straight-line distance.

    Uses an equirectangular approximation, which is accurate to well under
    1% over the few kilometres that matter here, and the station table is
    small enough to scan. Returns None if nothing is within
    NEAREST_STATION_MAX_METERS.
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            select id, name, latitude, longitude,
                   %(m)s * sqrt(
                     power(latitude - %(lat)s, 2)
                     + power((longitude - %(lng)s) * cos(radians(%(lat)s)), 2)
                   ) as distance_m
            from public.subway_stations
            order by distance_m asc
            limit 1
            """,
            {"lat": latitude, "lng": longitude, "m": _METERS_PER_DEGREE},
        )
        row = cur.fetchone()
    if row is None or row[4] > NEAREST_STATION_MAX_METERS:
        return None
    return {
        "id": str(row[0]),
        "name": row[1],
        "latitude": row[2],
        "longitude": row[3],
        "distance_m": round(row[4]),
    }


# food_spots.dietary_tags is empty for every seeded spot (the city's
# inspection data has no dietary field), so a tag filter on its own always
# returned nothing. Each known tag also matches the DOHMH cuisine
# categories and name words that clearly imply it. Deliberately
# conservative: no cuisine is assumed halal or kosher just from its region.
DIETARY_MATCHES: dict[str, dict[str, list[str]]] = {
    "vegan": {"cuisines": ["Vegan"], "name_words": ["vegan"]},
    "vegetarian": {
        "cuisines": ["Vegan", "Vegetarian"],
        "name_words": ["vegan", "vegetarian", "veggie"],
    },
    "halal": {"cuisines": [], "name_words": ["halal"]},
    "kosher": {"cuisines": ["Jewish/Kosher"], "name_words": ["kosher"]},
}

_TAG_SYNONYMS = {
    "plant-based": "vegan",
    "plant based": "vegan",
    "veggie": "vegetarian",
    "veg": "vegetarian",
}


def normalize_dietary_tags(tags: list[str] | None) -> list[str]:
    """Lower-case, trim, map synonyms ("plant-based" -> "vegan") and dedupe."""
    normalized: list[str] = []
    for tag in tags or []:
        clean = tag.strip().lower()
        clean = _TAG_SYNONYMS.get(clean, clean)
        if clean and clean not in normalized:
            normalized.append(clean)
    return normalized


def _dietary_condition(tag: str, index: int, params: dict) -> str:
    """SQL for one dietary tag: an explicit tag, or a cuisine/name that implies it."""
    match = DIETARY_MATCHES.get(tag, {"cuisines": [], "name_words": [tag]})
    tag_key, cuisines_key, names_key = f"tag_{index}", f"tag_cuisines_{index}", f"tag_names_{index}"
    params[tag_key] = [tag]
    params[cuisines_key] = match["cuisines"]
    params[names_key] = [f"%{word}%" for word in match["name_words"]]
    return (
        f"(fs.dietary_tags @> %({tag_key})s"
        f" or fs.cuisine = any(%({cuisines_key})s)"
        f" or fs.name ilike any(%({names_key})s))"
    )


def community_price_stats(conn: psycopg.Connection) -> dict:
    """Site-wide counts for the "help fill in prices" call to action.

    Aggregates only -- never which student submitted what.
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            select
                (select count(*) from public.price_submissions) as price_submissions,
                (select count(distinct user_id) from public.price_submissions) as contributors,
                (select count(*) from public.food_spots
                  where status = 'active' and price_source = 'community') as spots_priced_by_students,
                (select count(*) from public.food_spots
                  where status = 'active' and typical_meal_price_cents is null) as spots_without_price
            """
        )
        row = cur.fetchone()
    return {
        "price_submissions": row[0],
        "contributors": row[1],
        "spots_priced_by_students": row[2],
        "spots_without_price": row[3],
    }


def search_near_station(
    conn: psycopg.Connection,
    *,
    station_id: str,
    max_price_cents: int | None = None,
    cuisine: str | None = None,
    dietary_tags: list[str] | None = None,
    sort: str = "best",
    open_now: bool = False,
    open_late: bool = False,
) -> list[dict]:
    """Find active food spots linked to a station, filtered and ranked.

    When max_price_cents is set, a spot passes with a known price under it,
    or with no known price but a cuisine estimate under it (shown as "est.",
    reason "likely within budget"). Spots with neither are excluded -- we
    can't say a spot is "under $10" if we know nothing about its price.

    sort="distance" orders by walking time; sort="price" orders by the known
    price, or the cuisine estimate's typical price when there's no known
    price, with spots that have neither last. Either way the pool is the
    same nearest candidates, so "cheapest" never means "far away".

    open_now=True hides spots whose hours say they're closed right now;
    spots with unknown hours stay, since most spots don't have hours yet.
    open_late=True likewise hides only spots whose hours say they close
    before 10 PM today.
    """
    if sort not in SORT_OPTIONS:
        raise ValueError(f"sort must be one of {SORT_OPTIONS}")
    conditions = ["fs.status = 'active'", "ssd.station_id = %(station_id)s"]
    params: dict = {"station_id": station_id}

    if max_price_cents is not None:
        # A known price must fit; with no known price, the cuisine's typical
        # estimated price must fit (shown as "likely within budget").
        conditions.append(
            "(fs.typical_meal_price_cents <= %(max_price_cents)s"
            " or (fs.typical_meal_price_cents is null and est.typical_cents <= %(max_price_cents)s))"
        )
        params["max_price_cents"] = max_price_cents

    if cuisine:
        # Names count too: the city data has no "Halal" or "Ramen" cuisine,
        # but plenty of spots say so in their name.
        conditions.append("(fs.cuisine ilike %(cuisine)s or fs.name ilike %(cuisine)s)")
        params["cuisine"] = f"%{cuisine}%"

    for index, tag in enumerate(normalize_dietary_tags(dietary_tags)):
        conditions.append(_dietary_condition(tag, index, params))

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
                (select count(*) from public.favorites fav where fav.spot_id = fs.id) as favorites_count,
                fs.price_source::text,
                est.low_cents,
                est.typical_cents,
                est.high_cents,
                fs.hours
            from public.food_spots fs
            join public.spot_station_distances ssd on ssd.spot_id = fs.id
            left join public.cuisine_price_estimates est
              on est.cuisine = fs.cuisine and fs.typical_meal_price_cents is null
            where {where_clause}
            order by ssd.walk_minutes asc
            limit {MAX_RESULTS * 4}
            """,
            params,
        )
        rows = cur.fetchall()

    now = now_in_new_york()
    spots_by_id = {}
    candidates = []
    for row in rows:
        is_open, hours_label = open_status(row[14], now)
        if open_now and is_open is False:
            continue
        if open_late and is_open_late(row[14], now) is False:
            continue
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
            "price_source": row[10],
            "estimated_price_low_cents": row[11],
            "estimated_price_cents": row[12],
            "estimated_price_high_cents": row[13],
            "walk_minutes": row[6],
            "open_now": is_open,
            "hours_label": hours_label,
        }
        candidates.append(
            {
                "spot_id": spot_id,
                "walk_minutes": row[6],
                "price_cents": row[7],
                "health_grade": row[8],
                "favorites_count": row[9],
                "estimated_price_cents": row[12],
                "estimated_range": (row[11], row[13]) if row[11] is not None else None,
            }
        )

    ranked = rank_spots(candidates)  # best first; ties keep this order below
    if sort == "distance":
        ranked.sort(key=lambda r: spots_by_id[r.spot_id]["walk_minutes"])
    elif sort == "price":
        ranked.sort(key=lambda r: _price_sort_key(spots_by_id[r.spot_id]))
    ranked = ranked[:MAX_RESULTS]

    results = []
    for r in ranked:
        spot = spots_by_id[r.spot_id]
        reason = r.reason
        if (
            max_price_cents is not None
            and spot["typical_meal_price_cents"] is None
            and spot["estimated_price_cents"] is not None
        ):
            reason += ", likely within budget"
        results.append({**spot, "score": r.score, "reason": reason})
    return results


def _price_sort_key(spot: dict) -> tuple[int, int, float]:
    """Known price first, then estimated typical price, then unpriced spots;
    the closer spot wins a tie."""
    if spot["typical_meal_price_cents"] is not None:
        return (0, spot["typical_meal_price_cents"], spot["walk_minutes"])
    if spot["estimated_price_cents"] is not None:
        return (0, spot["estimated_price_cents"], spot["walk_minutes"])
    return (1, 0, spot["walk_minutes"])
