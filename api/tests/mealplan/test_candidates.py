"""Integration tests against a real local Postgres instance (supabase start).

Skipped automatically if DATABASE_URL isn't set or the DB isn't reachable.
"""

from __future__ import annotations

import os

import psycopg
import pytest

from app.mealplan.candidates import build_day_candidates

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


def test_resolves_station_and_fetches_candidates(conn: psycopg.Connection) -> None:
    days = [{"day_of_week": 0, "meal_label": "Lunch", "station_query": "34 St-Penn Station"}]

    result = build_day_candidates(
        conn, days=days, weekly_budget_cents=None, dietary_tags=None
    )

    assert len(result) == 1
    assert result[0].station is not None
    assert len(result[0].candidates) > 0
    assert result[0].error is None


def test_unknown_station_produces_an_error_not_a_crash(conn: psycopg.Connection) -> None:
    days = [{"day_of_week": 0, "meal_label": "Lunch", "station_query": "Not A Real Station Xyz"}]

    result = build_day_candidates(
        conn, days=days, weekly_budget_cents=None, dietary_tags=None
    )

    assert result[0].station is None
    assert result[0].candidates == []
    assert "Not A Real Station Xyz" in result[0].error


def test_budget_is_split_evenly_across_days(conn: psycopg.Connection) -> None:
    days = [
        {"day_of_week": 0, "meal_label": "Lunch", "station_query": "34 St-Penn Station"},
        {"day_of_week": 1, "meal_label": "Lunch", "station_query": "34 St-Penn Station"},
    ]

    result = build_day_candidates(
        conn, days=days, weekly_budget_cents=2000, dietary_tags=None
    )

    assert result[0].per_meal_budget_cents == 1000
    assert result[1].per_meal_budget_cents == 1000
    # Every returned candidate respects that per-day cap: a known price under
    # it, or (no known price) a cuisine estimate under it. A spot with neither
    # is never offered once there is a budget.
    for day in result:
        for candidate in day.candidates:
            price = candidate["typical_meal_price_cents"]
            if price is None:
                price = candidate["estimated_price_cents"]
            assert price is not None
            assert price <= 1000
