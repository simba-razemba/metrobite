"""Integration tests against a real local Postgres instance (supabase start).

Skipped automatically if DATABASE_URL isn't set or the DB isn't reachable --
these need the live seeded database, not a mock.
"""

from __future__ import annotations

import os

import psycopg
import pytest

from app.search import query as search_query

DATABASE_URL = os.environ.get("DATABASE_URL")


def _can_connect() -> bool:
    if not DATABASE_URL:
        return False
    try:
        with psycopg.connect(DATABASE_URL, connect_timeout=2):
            return True
    except psycopg.OperationalError:
        return False


pytestmark = pytest.mark.skipif(
    not _can_connect(), reason="DATABASE_URL not set or Postgres not reachable"
)


@pytest.fixture
def conn():
    with psycopg.connect(DATABASE_URL) as connection:
        yield connection


def test_find_station_matches_by_partial_name(conn: psycopg.Connection) -> None:
    station = search_query.find_station(conn, "Union Sq")
    assert station is not None
    assert "Union Sq" in station["name"]


def test_find_station_returns_none_for_nonsense_query(conn: psycopg.Connection) -> None:
    assert search_query.find_station(conn, "Not A Real Station Name Xyz") is None


@pytest.mark.parametrize(
    ("query", "expected_substring"),
    [
        ("Union Square", "Union Sq"),
        ("Columbus Circle", "Columbus Circle"),
        ("Herald Square", "Herald Sq"),
        ("Astor Place", "Astor Pl"),
    ],
)
def test_find_station_fuzzy_matches_names_with_no_substring_overlap(
    conn: psycopg.Connection, query: str, expected_substring: str
) -> None:
    # These don't contain the real MTA name as a substring (e.g. "Union
    # Square" has no "Union Square" substring in "14 St-Union Sq") -- the
    # bug this covers (HANDOFF.md open issue #4).
    station = search_query.find_station(conn, query)
    assert station is not None
    assert expected_substring in station["name"]


def test_search_near_station_returns_ranked_results_with_full_fields(
    conn: psycopg.Connection,
) -> None:
    station = search_query.find_station(conn, "34 St-Penn Station")
    assert station is not None

    results = search_query.search_near_station(conn, station_id=station["id"])

    assert len(results) > 0
    first = results[0]
    assert {"id", "name", "cuisine", "address", "latitude", "longitude", "score", "reason"} <= set(
        first.keys()
    )
    # Results are sorted best-first.
    scores = [r["score"] for r in results]
    assert scores == sorted(scores, reverse=True)


def test_search_near_station_excludes_spots_with_unknown_price_when_filtering(
    conn: psycopg.Connection,
) -> None:
    station = search_query.find_station(conn, "34 St-Penn Station")
    assert station is not None

    unfiltered = search_query.search_near_station(conn, station_id=station["id"])
    filtered = search_query.search_near_station(
        conn, station_id=station["id"], max_price_cents=1000
    )

    # Every filtered result is under the cap: a known price, or (no known
    # price) a cuisine estimate, which the card labels "est." ...
    for r in filtered:
        price = r["typical_meal_price_cents"]
        if price is None:
            price = r["estimated_price_cents"]
        assert price is not None and price <= 1000

    # ...and at least one spot with neither a price nor an estimate that would
    # otherwise rank near this station is excluded once a price filter is applied. (Not
    # a raw length comparison: both lists are independently capped at
    # MAX_RESULTS, so a station with >= MAX_RESULTS priced spots nearby
    # can have equal-length filtered/unfiltered lists even though
    # filtering is working correctly.)
    unknown_price_ids = {
        r["id"]
        for r in unfiltered
        if r["typical_meal_price_cents"] is None and r["estimated_price_cents"] is None
    }
    assert unknown_price_ids, "fixture assumption: this station has unpriced spots nearby"
    filtered_ids = {r["id"] for r in filtered}
    assert not (unknown_price_ids & filtered_ids)


def test_find_nearest_station_returns_closest_station_with_distance(
    conn: psycopg.Connection,
) -> None:
    # Union Square park, a short walk from the 14 St-Union Sq station.
    station = search_query.find_nearest_station(conn, 40.7359, -73.9906)
    assert station is not None
    assert "Union Sq" in station["name"]
    assert 0 <= station["distance_m"] < 500


def test_find_nearest_station_returns_none_far_from_the_subway(
    conn: psycopg.Connection,
) -> None:
    # Middle of the Atlantic Ocean.
    assert search_query.find_nearest_station(conn, 40.0, -60.0) is None


def test_dietary_tag_matches_cuisine_and_name_when_tags_are_empty(
    conn: psycopg.Connection,
) -> None:
    # Seeded spots never have dietary_tags set, so "vegan"/"halal" must
    # still find spots via their DOHMH cuisine or their name.
    station = search_query.find_station(conn, "Union Sq")
    assert station is not None
    for tag in ["vegan", "vegetarian", "halal"]:
        spots = search_query.search_near_station(
            conn, station_id=station["id"], dietary_tags=[tag]
        )
        for spot in spots:
            text = f"{spot['cuisine']} {spot['name']}".lower()
            assert tag in text or (tag == "vegetarian" and ("vegan" in text or "veggie" in text))


def test_cuisine_filter_also_matches_names(conn: psycopg.Connection) -> None:
    station = search_query.find_station(conn, "Union Sq")
    assert station is not None
    spots = search_query.search_near_station(conn, station_id=station["id"], cuisine="halal")
    assert all("halal" in f"{s['cuisine']} {s['name']}".lower() for s in spots)


def test_community_price_stats_returns_non_negative_counts(conn: psycopg.Connection) -> None:
    stats = search_query.community_price_stats(conn)
    assert set(stats) == {
        "price_submissions",
        "contributors",
        "spots_priced_by_students",
        "spots_without_price",
    }
    assert all(isinstance(v, int) and v >= 0 for v in stats.values())
    assert stats["contributors"] <= stats["price_submissions"]


def test_search_results_include_price_source(conn: psycopg.Connection) -> None:
    station = search_query.find_station(conn, "Union Sq")
    assert station is not None
    spots = search_query.search_near_station(conn, station_id=station["id"])
    assert spots
    assert all(s["price_source"] in {"hand_checked", "community", "unknown"} for s in spots)


def test_unpriced_spots_get_cuisine_estimate_and_count_toward_budget(
    conn: psycopg.Connection,
) -> None:
    station = search_query.find_station(conn, "Union Sq")
    assert station is not None
    spots = search_query.search_near_station(conn, station_id=station["id"])
    for spot in spots:
        if spot["typical_meal_price_cents"] is not None:
            assert spot["estimated_price_cents"] is None
        elif spot["estimated_price_cents"] is not None:
            assert spot["estimated_price_low_cents"] <= spot["estimated_price_cents"]
            assert spot["estimated_price_cents"] <= spot["estimated_price_high_cents"]
            assert "est." in spot["reason"]

    budget = search_query.search_near_station(conn, station_id=station["id"], max_price_cents=1000)
    for spot in budget:
        price = spot["typical_meal_price_cents"]
        if price is not None:
            assert price <= 1000
        else:
            assert spot["estimated_price_cents"] <= 1000
            assert spot["reason"].endswith("likely within budget")


def test_sort_by_distance_and_price(conn: psycopg.Connection) -> None:
    station = search_query.find_station(conn, "Union Sq")
    assert station is not None
    by_distance = search_query.search_near_station(conn, station_id=station["id"], sort="distance")
    walks = [s["walk_minutes"] for s in by_distance]
    assert walks == sorted(walks)

    by_price = search_query.search_near_station(conn, station_id=station["id"], sort="price")
    prices = [
        s["typical_meal_price_cents"] if s["typical_meal_price_cents"] is not None
        else s["estimated_price_cents"]
        for s in by_price
    ]
    known = [p for p in prices if p is not None]
    assert known == sorted(known)
    # Spots with no price or estimate come after every priced one.
    if None in prices:
        assert all(p is None for p in prices[prices.index(None):])


def test_open_now_hides_only_spots_known_to_be_closed(conn: psycopg.Connection) -> None:
    station = search_query.find_station(conn, "Union Sq")
    assert station is not None
    everything = search_query.search_near_station(conn, station_id=station["id"])
    open_only = search_query.search_near_station(conn, station_id=station["id"], open_now=True)
    assert all(s["open_now"] is not False for s in open_only)
    unknown_before = {s["id"] for s in everything if s["open_now"] is None}
    unknown_after = {s["id"] for s in open_only if s["open_now"] is None}
    assert unknown_after == unknown_before or len(open_only) == search_query.MAX_RESULTS
