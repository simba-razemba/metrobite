"""Integration tests for moderating student-submitted spots (real Postgres).

Skipped automatically if DATABASE_URL isn't set or the DB isn't reachable.
"""

from __future__ import annotations

import os
import uuid

import psycopg
import pytest

from app.moderation import spot_submissions as subs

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
def student_id(conn: psycopg.Connection):
    uid = uuid.uuid4()
    with conn.cursor() as cur:
        cur.execute("insert into auth.users (id, email) values (%s, %s)", (uid, f"spot-{uid}@example.com"))
        cur.execute(
            "insert into public.profiles (id, name) values (%s, %s) "
            "on conflict (id) do update set name = excluded.name",
            (uid, "Spot Submitter"),
        )
    yield uid
    with conn.cursor() as cur:
        cur.execute("delete from public.food_spots where created_by = %s", (uid,))
        cur.execute("delete from auth.users where id = %s", (uid,))


def _station(conn: psycopg.Connection) -> tuple[float, float]:
    with conn.cursor() as cur:
        cur.execute("select latitude, longitude from public.subway_stations limit 1")
        return cur.fetchone()


def _submit(conn, student_id, lat, lon, price=None) -> str:
    with conn.cursor() as cur:
        cur.execute(
            """
            insert into public.spot_submissions
                (submitter_id, name, cuisine, address, latitude, longitude, typical_meal_price_cents)
            values (%s, 'Test New Spot', 'Pizza', '1 Test St', %s, %s, %s) returning id
            """,
            (student_id, lat, lon, price),
        )
        return str(cur.fetchone()[0])


def test_approving_creates_a_linked_priced_spot(conn, student_id) -> None:
    lat, lon = _station(conn)
    sid = _submit(conn, student_id, lat + 0.001, lon, price=650)
    assert any(s["id"] == sid for s in subs.list_spot_submissions(conn))

    result = subs.approve_spot_submission(conn, sid)
    assert result["status"] == "approved" and result["stations_linked"] >= 1
    with conn.cursor() as cur:
        cur.execute(
            "select name, status::text, typical_meal_price_cents, price_source::text "
            "from public.food_spots where id = %s",
            (result["spot_id"],),
        )
        assert cur.fetchone() == ("Test New Spot", "active", 650, "community")
        cur.execute("select count(*) from public.spot_station_distances where spot_id = %s",
                    (result["spot_id"],))
        assert cur.fetchone()[0] == result["stations_linked"]

    with pytest.raises(subs.SubmissionError, match="already approved"):
        subs.approve_spot_submission(conn, sid)


def test_a_spot_far_from_every_station_cannot_be_approved(conn, student_id) -> None:
    # Staten Island's south shore: inside the allowed box, far from Manhattan stations.
    sid = _submit(conn, student_id, 40.51, -74.24)
    with pytest.raises(subs.SubmissionError, match="No subway station within"):
        subs.approve_spot_submission(conn, sid)


def test_reject_and_unknown_ids(conn, student_id) -> None:
    lat, lon = _station(conn)
    sid = _submit(conn, student_id, lat, lon)
    assert subs.reject_spot_submission(conn, sid)["status"] == "rejected"
    with pytest.raises(subs.SubmissionError, match="already rejected"):
        subs.reject_spot_submission(conn, sid)
    assert subs.reject_spot_submission(conn, str(uuid.uuid4())) is None
