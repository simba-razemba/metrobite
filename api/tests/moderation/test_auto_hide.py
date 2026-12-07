"""Success criterion: "flagged spots stop showing up in search results".

Two *different* students reporting a spot closed hides it from search
(migration 20261130000000_flag_spot_after_closed_reports.sql). Until
2026-12-08 this was only checked by hand once; this test checks it end to
end, through the same search function the API uses.

Needs a real Postgres with the migrations applied (skipped otherwise); CI
builds one on every push.
"""

from __future__ import annotations

import os
import uuid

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
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        yield connection


def _make_student(conn: psycopg.Connection, made: list) -> uuid.UUID:
    uid = uuid.uuid4()
    with conn.cursor() as cur:
        cur.execute("insert into auth.users (id, email) values (%s, %s)", (uid, f"hide-{uid}@example.com"))
        cur.execute(
            "insert into public.profiles (id, name) values (%s, %s) "
            "on conflict (id) do update set name = excluded.name",
            (uid, "Hide Test Student"),
        )
    made.append(uid)
    return uid


@pytest.fixture
def students(conn: psycopg.Connection):
    made: list[uuid.UUID] = []
    yield lambda: _make_student(conn, made)
    with conn.cursor() as cur:
        for uid in made:
            cur.execute("delete from auth.users where id = %s", (uid,))


@pytest.fixture
def station(conn: psycopg.Connection) -> dict:
    found = search_query.find_station(conn, "Union Sq")
    assert found is not None, "needs a Union Sq station (the CI fixture seed has one)"
    return found


@pytest.fixture
def spot_id(conn: psycopg.Connection, station: dict):
    with conn.cursor() as cur:
        cur.execute(
            "insert into public.food_spots (name, cuisine, typical_meal_price_cents, price_source, latitude, longitude) "
            "values ('Hide Test Deli', 'Deli', 700, 'community', %s, %s) returning id",
            (station["latitude"], station["longitude"]),
        )
        sid = cur.fetchone()[0]
        cur.execute(
            "insert into public.spot_station_distances (spot_id, station_id, meters, walk_minutes) "
            "values (%s, %s, 0, 0)",
            (sid, station["id"]),
        )
    yield sid
    with conn.cursor() as cur:
        cur.execute("delete from public.food_spots where id = %s", (sid,))


def _report(conn: psycopg.Connection, spot_id, reporter, issue: str = "closed") -> None:
    with conn.cursor() as cur:
        cur.execute(
            "insert into public.community_reports (spot_id, reporter_id, issue) values (%s, %s, %s)",
            (spot_id, reporter, issue),
        )


def _in_search(conn: psycopg.Connection, station: dict, spot_id) -> bool:
    spots = search_query.search_near_station(conn, station_id=station["id"], sort="distance")
    return str(spot_id) in {str(s["id"]) for s in spots}


def _status(conn: psycopg.Connection, spot_id) -> str:
    with conn.cursor() as cur:
        cur.execute("select status::text from public.food_spots where id = %s", (spot_id,))
        return cur.fetchone()[0]


def test_two_different_students_reporting_closed_hides_the_spot(conn, station, spot_id, students) -> None:
    first, second = students(), students()
    assert _in_search(conn, station, spot_id)

    _report(conn, spot_id, first)
    assert _in_search(conn, station, spot_id), "one report must not hide a spot"

    _report(conn, spot_id, second)
    assert _status(conn, spot_id) == "flagged"
    assert not _in_search(conn, station, spot_id)


def test_the_same_student_twice_does_not_hide_the_spot(conn, station, spot_id, students) -> None:
    student = students()
    _report(conn, spot_id, student)
    _report(conn, spot_id, student)
    assert _status(conn, spot_id) == "active"
    assert _in_search(conn, station, spot_id)


def test_other_kinds_of_report_never_hide_the_spot(conn, station, spot_id, students) -> None:
    for issue in ["wrong_price", "wrong_hours", "wrong_address", "other"]:
        _report(conn, spot_id, students(), issue)
    _report(conn, spot_id, students())  # only one 'closed' reporter
    assert _status(conn, spot_id) == "active"
    assert _in_search(conn, station, spot_id)


def test_a_moderator_restore_brings_it_back(conn, station, spot_id, students) -> None:
    _report(conn, spot_id, students())
    _report(conn, spot_id, students())
    assert not _in_search(conn, station, spot_id)
    with conn.cursor() as cur:
        cur.execute("update public.food_spots set status = 'active' where id = %s", (spot_id,))
    assert _in_search(conn, station, spot_id)
