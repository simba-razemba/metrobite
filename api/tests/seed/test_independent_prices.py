"""Tests for the independent price list, including the rule that a price under
$4 is treated as one item rather than a meal. The database tests run against
a local Postgres (supabase start) and are skipped without DATABASE_URL."""

from __future__ import annotations

import os

import psycopg
import pytest

from app.seed import independent_prices as ip


def test_prices_are_positive_cents() -> None:
    assert all(isinstance(c, int) and c > 0 for c in ip.PRICES.values())


def test_low_price_is_not_a_meal() -> None:
    assert not ip.is_plausible_meal_price("BALTHAZAR", 300)
    assert not ip.is_plausible_meal_price("WEATHER UP", 100)


def test_four_dollars_and_up_is_a_meal() -> None:
    assert ip.is_plausible_meal_price("ANY SPOT", ip.MIN_MEAL_CENTS)
    assert ip.is_plausible_meal_price("ANY SPOT", 1200)


def test_dollar_slice_shops_keep_their_two_slice_price() -> None:
    assert ip.is_plausible_meal_price("$1.50 FRESH PIZZA", 300)
    assert ip.DOLLAR_SLICE_SHOPS <= ip.PRICES.keys()


DATABASE_URL = os.environ.get("DATABASE_URL")


def _can_connect() -> bool:
    if not DATABASE_URL:
        return False
    try:
        with psycopg.connect(DATABASE_URL, connect_timeout=2):
            return True
    except psycopg.OperationalError:
        return False


needs_db = pytest.mark.skipif(
    not _can_connect(), reason="DATABASE_URL not set or Postgres not reachable"
)

CHEAP = "TEST ONE-ITEM SPOT"
MEAL = "TEST REAL MEAL SPOT"


@pytest.fixture
def spots(monkeypatch):
    monkeypatch.setattr(ip, "PRICES", {CHEAP: 300, MEAL: 900})
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        with conn.cursor() as cur:
            ids = {}
            for key, name, price, source in [
                ("cheap_hand", CHEAP, 300, "hand_checked"),
                ("cheap_community", CHEAP, 300, "community"),
                ("meal", MEAL, None, "unknown"),
            ]:
                cur.execute(
                    "insert into public.food_spots (name, typical_meal_price_cents, price_source) "
                    "values (%s, %s, %s) returning id",
                    (name, price, source),
                )
                ids[key] = cur.fetchone()[0]
        yield conn, ids
        with conn.cursor() as cur:
            cur.execute("delete from public.food_spots where name in (%s, %s)", (CHEAP, MEAL))


def _price(conn, spot_id):
    with conn.cursor() as cur:
        cur.execute(
            "select typical_meal_price_cents, price_source::text from public.food_spots where id = %s",
            (spot_id,),
        )
        return cur.fetchone()


@needs_db
def test_clear_sets_one_item_prices_back_to_unknown(spots) -> None:
    conn, ids = spots
    cleared = ip.clear_implausible_prices(conn)
    assert cleared == {CHEAP: 1}
    assert _price(conn, ids["cheap_hand"]) == (None, "unknown")
    # A price students submitted is theirs, not ours to clear.
    assert _price(conn, ids["cheap_community"]) == (300, "community")


@needs_db
def test_apply_skips_one_item_prices(spots) -> None:
    conn, ids = spots
    ip.clear_implausible_prices(conn)
    updated = ip.apply_independent_prices(conn)
    assert updated == {MEAL: 1}
    assert _price(conn, ids["meal"]) == (900, "hand_checked")
    assert _price(conn, ids["cheap_hand"]) == (None, "unknown")
