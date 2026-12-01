"""Integration tests against a real local Postgres instance (supabase start).

Tests the price_submissions -> food_spots trigger directly at the SQL
level (see supabase/migrations/20261101000000_price_submissions.sql) --
there's no Python module wrapping this, students submit straight from
the browser via supabase-js, RLS-enforced. Skipped automatically if
DATABASE_URL isn't set or the DB isn't reachable.
"""

from __future__ import annotations

import os
import uuid

import psycopg
import pytest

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
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        yield connection


@pytest.fixture
def user_id(conn: psycopg.Connection):
    uid = uuid.uuid4()
    email = f"price-submission-test-{uid}@example.com"
    with conn.cursor() as cur:
        cur.execute("insert into auth.users (id, email) values (%s, %s)", (uid, email))
        cur.execute("insert into public.profiles (id, name) values (%s, %s) "
            "on conflict (id) do update set name = excluded.name", (uid, "Test Student"))
    yield uid
    with conn.cursor() as cur:
        cur.execute("delete from auth.users where id = %s", (uid,))


@pytest.fixture
def spot_id(conn: psycopg.Connection):
    with conn.cursor() as cur:
        cur.execute(
            "insert into public.food_spots (name, price_source) values (%s, 'unknown') returning id",
            ("Test Submission Spot",),
        )
        sid = cur.fetchone()[0]
    yield sid
    with conn.cursor() as cur:
        cur.execute("delete from public.food_spots where id = %s", (sid,))


def _submit(conn: psycopg.Connection, spot_id, user_id, price_cents: int) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "insert into public.price_submissions (spot_id, user_id, price_cents) values (%s, %s, %s)",
            (spot_id, user_id, price_cents),
        )


def _spot_price(conn: psycopg.Connection, spot_id):
    with conn.cursor() as cur:
        cur.execute(
            "select typical_meal_price_cents, price_source from public.food_spots where id = %s",
            (spot_id,),
        )
        return cur.fetchone()


def test_single_submission_sets_price_and_flips_source(
    conn: psycopg.Connection, spot_id, user_id
) -> None:
    _submit(conn, spot_id, user_id, 500)
    assert _spot_price(conn, spot_id) == (500, "community")


def test_multiple_submissions_set_price_to_median(
    conn: psycopg.Connection, spot_id, user_id
) -> None:
    for cents in (500, 700, 900):
        _submit(conn, spot_id, user_id, cents)
    assert _spot_price(conn, spot_id) == (700, "community")


def test_submission_never_overwrites_a_hand_checked_price(
    conn: psycopg.Connection, user_id
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "insert into public.food_spots (name, price_source, typical_meal_price_cents) "
            "values (%s, 'hand_checked', 999) returning id",
            ("Test Hand-Checked Spot",),
        )
        hc_spot_id = cur.fetchone()[0]
    try:
        _submit(conn, hc_spot_id, user_id, 100)
        assert _spot_price(conn, hc_spot_id) == (999, "hand_checked")
    finally:
        with conn.cursor() as cur:
            cur.execute("delete from public.food_spots where id = %s", (hc_spot_id,))
