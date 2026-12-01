"""Integration tests against a real local Postgres instance (supabase start).

Skipped automatically if DATABASE_URL isn't set or the DB isn't reachable --
these exercise real community_reports/food_spots rows, not a mock.
"""

from __future__ import annotations

import os
import uuid

import psycopg
import pytest

from app.moderation import reports as moderation_reports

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
def reporter_id(conn: psycopg.Connection):
    uid = uuid.uuid4()
    email = f"moderation-test-{uid}@example.com"
    with conn.cursor() as cur:
        cur.execute("insert into auth.users (id, email) values (%s, %s)", (uid, email))
        cur.execute("insert into public.profiles (id, name) values (%s, %s) "
            "on conflict (id) do update set name = excluded.name", (uid, "Test Reporter"))
    yield uid
    with conn.cursor() as cur:
        cur.execute("delete from auth.users where id = %s", (uid,))


@pytest.fixture
def spot_id(conn: psycopg.Connection):
    with conn.cursor() as cur:
        cur.execute(
            "insert into public.food_spots (name, price_source) values (%s, 'unknown') returning id",
            ("Test Moderation Spot",),
        )
        sid = cur.fetchone()[0]
    yield sid
    with conn.cursor() as cur:
        cur.execute("delete from public.food_spots where id = %s", (sid,))


@pytest.fixture
def report_id(conn: psycopg.Connection, spot_id, reporter_id):
    with conn.cursor() as cur:
        cur.execute(
            "insert into public.community_reports (spot_id, reporter_id, issue, description) "
            "values (%s, %s, 'closed', %s) returning id",
            (spot_id, reporter_id, "Permanently closed per the sign on the door"),
        )
        rid = cur.fetchone()[0]
    return rid


def test_list_reports_includes_open_report_with_spot_context(
    conn: psycopg.Connection, report_id, spot_id
) -> None:
    open_reports = moderation_reports.list_reports(conn, status="open")
    ids = {r["id"] for r in open_reports}
    assert str(report_id) in ids
    report = next(r for r in open_reports if r["id"] == str(report_id))
    assert report["spot_id"] == str(spot_id)
    assert report["spot_name"] == "Test Moderation Spot"
    assert report["issue"] == "closed"


def test_resolve_report_updates_status_and_returns_row(
    conn: psycopg.Connection, report_id
) -> None:
    updated = moderation_reports.resolve_report(conn, str(report_id), resolution="resolved")
    assert updated is not None
    assert updated["status"] == "resolved"


def test_resolve_report_can_also_flip_spot_status(
    conn: psycopg.Connection, report_id, spot_id
) -> None:
    updated = moderation_reports.resolve_report(
        conn, str(report_id), resolution="resolved", spot_status="closed"
    )
    assert updated["spot_status"] == "closed"

    with conn.cursor() as cur:
        cur.execute("select status from public.food_spots where id = %s", (spot_id,))
        assert cur.fetchone()[0] == "closed"


def test_resolve_report_without_spot_status_leaves_spot_untouched(
    conn: psycopg.Connection, report_id, spot_id
) -> None:
    moderation_reports.resolve_report(conn, str(report_id), resolution="rejected")

    with conn.cursor() as cur:
        cur.execute("select status from public.food_spots where id = %s", (spot_id,))
        assert cur.fetchone()[0] == "active"


def test_resolve_report_is_idempotent_on_an_already_decided_report(
    conn: psycopg.Connection, report_id
) -> None:
    first = moderation_reports.resolve_report(conn, str(report_id), resolution="resolved")
    second = moderation_reports.resolve_report(conn, str(report_id), resolution="rejected")

    # Already-resolved reports aren't re-decided by a second call --
    # status stays as the first resolution set it.
    assert first["status"] == "resolved"
    assert second["status"] == "resolved"


def test_resolve_report_returns_none_for_unknown_id(conn: psycopg.Connection) -> None:
    assert moderation_reports.resolve_report(conn, str(uuid.uuid4()), resolution="resolved") is None


def test_resolve_report_rejects_invalid_resolution(conn: psycopg.Connection, report_id) -> None:
    with pytest.raises(ValueError):
        moderation_reports.resolve_report(conn, str(report_id), resolution="not-a-real-status")


def test_list_reports_excludes_already_resolved_reports(
    conn: psycopg.Connection, report_id
) -> None:
    moderation_reports.resolve_report(conn, str(report_id), resolution="resolved")

    open_reports = moderation_reports.list_reports(conn, status="open")
    assert str(report_id) not in {r["id"] for r in open_reports}
