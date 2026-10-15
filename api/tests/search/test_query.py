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

    # DOHMH-seeded spots have no price data, so a $10 filter must shrink
    # the result set, not just pass everything through.
    assert len(filtered) < len(unfiltered)
