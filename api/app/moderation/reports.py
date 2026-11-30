"""Service-role moderation of community reports.

`community_reports` intentionally has no client-side `update` RLS policy
(see supabase/migrations/20261012000000_init.sql) -- a student can file a
report but can't resolve it or anyone else's. Resolving a report, and
deciding whether it should flip a spot's status, is a human-moderator
action done through this API with the admin token, using the same direct
Postgres connection the rest of the API uses (which already bypasses RLS).

One automatic rule applies on submission: once two different students have
open 'closed' reports for a spot, a database trigger
(supabase/migrations/20261130000000_flag_spot_after_closed_reports.sql)
flips it from 'active' to 'flagged', which hides it from search until a
moderator confirms it ('closed') or restores it ('active') here. Every
other change to a spot's status is still a moderator's explicit choice.
"""

from __future__ import annotations

import psycopg

RESOLUTIONS = ("resolved", "rejected")
SPOT_STATUSES = ("active", "closed", "flagged")


def list_reports(conn: psycopg.Connection, *, status: str = "open") -> list[dict]:
    """Reports with the given status, newest first, joined with spot context."""
    with conn.cursor() as cur:
        cur.execute(
            """
            select
                cr.id,
                cr.spot_id,
                fs.name as spot_name,
                fs.status as spot_status,
                cr.reporter_id,
                cr.issue,
                cr.description,
                cr.status,
                cr.created_at
            from public.community_reports cr
            join public.food_spots fs on fs.id = cr.spot_id
            where cr.status = %(status)s
            order by cr.created_at desc
            """,
            {"status": status},
        )
        rows = cur.fetchall()

    return [
        {
            "id": str(row[0]),
            "spot_id": str(row[1]),
            "spot_name": row[2],
            "spot_status": row[3],
            "reporter_id": str(row[4]),
            "issue": row[5],
            "description": row[6],
            "status": row[7],
            "created_at": row[8].isoformat(),
        }
        for row in rows
    ]


def resolve_report(
    conn: psycopg.Connection,
    report_id: str,
    *,
    resolution: str,
    spot_status: str | None = None,
) -> dict | None:
    """Mark a report resolved/rejected, optionally updating its spot's status.

    Returns the updated report, or None if report_id doesn't exist. Only
    a report currently 'open' is updated -- resolving an already-decided
    report is a no-op that still returns its (unchanged) current row, so
    a moderator retrying a request doesn't error.
    """
    if resolution not in RESOLUTIONS:
        raise ValueError(f"resolution must be one of {RESOLUTIONS}, got {resolution!r}")
    if spot_status is not None and spot_status not in SPOT_STATUSES:
        raise ValueError(f"spot_status must be one of {SPOT_STATUSES}, got {spot_status!r}")

    with conn.cursor() as cur:
        cur.execute(
            """
            update public.community_reports
            set status = %(resolution)s
            where id = %(report_id)s and status = 'open'
            returning spot_id
            """,
            {"resolution": resolution, "report_id": report_id},
        )
        updated = cur.fetchone()

        if updated is not None and spot_status is not None:
            cur.execute(
                "update public.food_spots set status = %(spot_status)s, updated_at = now() "
                "where id = %(spot_id)s",
                {"spot_status": spot_status, "spot_id": updated[0]},
            )

        cur.execute(
            """
            select
                cr.id, cr.spot_id, fs.name, fs.status, cr.reporter_id,
                cr.issue, cr.description, cr.status, cr.created_at
            from public.community_reports cr
            join public.food_spots fs on fs.id = cr.spot_id
            where cr.id = %(report_id)s
            """,
            {"report_id": report_id},
        )
        row = cur.fetchone()

    if row is None:
        return None
    return {
        "id": str(row[0]),
        "spot_id": str(row[1]),
        "spot_name": row[2],
        "spot_status": row[3],
        "reporter_id": str(row[4]),
        "issue": row[5],
        "description": row[6],
        "status": row[7],
        "created_at": row[8].isoformat(),
    }
