"""Moderator review of student-submitted food spots.

Students insert rows into public.spot_submissions (RLS: their own, always
'pending'). Approving one here -- through the admin-token API, on the same
direct Postgres connection that bypasses RLS -- creates the food_spots row,
links it to every station within walking distance (the same rule the seed
uses, app.seed.distances), and records the submitted price as a normal
price_submissions row so the existing median trigger sets the spot's price.
"""

from __future__ import annotations

import psycopg

from app.search.query import find_nearest_station
from app.seed.distances import MAX_LINK_METERS, compute_spot_station_links


class SubmissionError(ValueError):
    """The submission can't be approved as it stands (shown to the moderator)."""


def list_spot_submissions(conn: psycopg.Connection, *, status: str = "pending") -> list[dict]:
    """Submissions with the given status, oldest first, with the nearest station."""
    with conn.cursor() as cur:
        cur.execute(
            """
            select id, submitter_id, name, cuisine, address, latitude, longitude,
                   typical_meal_price_cents, notes, status::text, created_at
            from public.spot_submissions
            where status = %(status)s
            order by created_at asc
            """,
            {"status": status},
        )
        rows = cur.fetchall()
    submissions = []
    for row in rows:
        nearest = find_nearest_station(conn, row[5], row[6])
        submissions.append(
            {
                "id": str(row[0]),
                "submitter_id": str(row[1]),
                "name": row[2],
                "cuisine": row[3],
                "address": row[4],
                "latitude": row[5],
                "longitude": row[6],
                "typical_meal_price_cents": row[7],
                "notes": row[8],
                "status": row[9],
                "created_at": row[10].isoformat(),
                "nearest_station": nearest["name"] if nearest else None,
                "nearest_station_meters": nearest["distance_m"] if nearest else None,
            }
        )
    return submissions


def approve_spot_submission(conn: psycopg.Connection, submission_id: str) -> dict | None:
    """Create the spot from a pending submission. None if no such submission.

    Raises SubmissionError if it was already decided or no station is within
    walking distance (it would never show up in search).
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            select submitter_id, name, cuisine, address, latitude, longitude,
                   typical_meal_price_cents, status::text
            from public.spot_submissions
            where id = %(id)s
            for update
            """,
            {"id": submission_id},
        )
        row = cur.fetchone()
        if row is None:
            return None
        submitter_id, name, cuisine, address, lat, lon, price_cents, status = row
        if status != "pending":
            raise SubmissionError(f"This submission was already {status}.")

        cur.execute("select id, latitude, longitude from public.subway_stations")
        stations = [{"id": r[0], "latitude": r[1], "longitude": r[2]} for r in cur.fetchall()]
        links = compute_spot_station_links(
            [{"id": None, "latitude": lat, "longitude": lon}], stations
        )
        if not links:
            raise SubmissionError(
                f"No subway station within {MAX_LINK_METERS:.0f} m of this location, "
                "so it would never appear in search. Check the pin, or reject it."
            )

        cur.execute(
            """
            insert into public.food_spots
                (name, cuisine, address, latitude, longitude, status, created_by)
            values (%(name)s, %(cuisine)s, %(address)s, %(lat)s, %(lon)s, 'active', %(by)s)
            returning id
            """,
            {"name": name.strip(), "cuisine": cuisine, "address": address.strip(),
             "lat": lat, "lon": lon, "by": submitter_id},
        )
        spot_id = cur.fetchone()[0]
        cur.executemany(
            """
            insert into public.spot_station_distances (spot_id, station_id, meters, walk_minutes)
            values (%(spot_id)s, %(station_id)s, %(meters)s, %(walk_minutes)s)
            """,
            [{**link, "spot_id": spot_id} for link in links],
        )
        if price_cents is not None:
            # The price_submissions trigger sets the spot's price and source.
            cur.execute(
                "insert into public.price_submissions (spot_id, user_id, price_cents) "
                "values (%(spot)s, %(user)s, %(price)s)",
                {"spot": spot_id, "user": submitter_id, "price": price_cents},
            )
        cur.execute(
            """
            update public.spot_submissions
            set status = 'approved', created_spot_id = %(spot)s
            where id = %(id)s
            """,
            {"spot": spot_id, "id": submission_id},
        )
    conn.commit()
    return {"id": submission_id, "status": "approved", "spot_id": str(spot_id),
            "stations_linked": len(links)}


def reject_spot_submission(conn: psycopg.Connection, submission_id: str) -> dict | None:
    """Mark a pending submission rejected. None if no such submission."""
    with conn.cursor() as cur:
        cur.execute(
            """
            update public.spot_submissions set status = 'rejected'
            where id = %(id)s and status = 'pending'
            returning id
            """,
            {"id": submission_id},
        )
        if cur.fetchone() is None:
            cur.execute("select status::text from public.spot_submissions where id = %(id)s",
                        {"id": submission_id})
            existing = cur.fetchone()
            if existing is None:
                return None
            raise SubmissionError(f"This submission was already {existing[0]}.")
    conn.commit()
    return {"id": submission_id, "status": "rejected"}
