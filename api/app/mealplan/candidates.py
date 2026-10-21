"""Fetch real candidate spots for each day of a draft meal plan.

The LLM is only ever shown spots already resolved from the database for
the day's station -- it cannot introduce a spot that doesn't exist here,
per the proposal's "it can only pick from spots in the MetroBite
database" safeguard.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import psycopg

from app.search import query as search_query

CANDIDATES_PER_DAY = 6


@dataclass
class DayCandidates:
    day_of_week: int
    meal_label: str
    station_query: str
    station: dict | None
    per_meal_budget_cents: int | None
    candidates: list[dict] = field(default_factory=list)
    error: str | None = None


def build_day_candidates(
    conn: psycopg.Connection,
    *,
    days: list[dict],
    weekly_budget_cents: int | None,
    dietary_tags: list[str] | None,
) -> list[DayCandidates]:
    """One DayCandidates per requested day, in the given order.

    `days` items: {"day_of_week": int, "meal_label": str, "station_query": str}.
    Budget is split evenly across the requested days -- a simple, visible
    rule rather than a hidden optimization.
    """
    per_meal_budget_cents = (
        weekly_budget_cents // len(days) if weekly_budget_cents and days else None
    )

    results: list[DayCandidates] = []
    for day in days:
        station = search_query.find_station(conn, day["station_query"])
        if station is None:
            results.append(
                DayCandidates(
                    day_of_week=day["day_of_week"],
                    meal_label=day["meal_label"],
                    station_query=day["station_query"],
                    station=None,
                    per_meal_budget_cents=per_meal_budget_cents,
                    error=f"No subway station matching '{day['station_query']}'",
                )
            )
            continue

        spots = search_query.search_near_station(
            conn,
            station_id=station["id"],
            max_price_cents=per_meal_budget_cents,
            dietary_tags=dietary_tags,
        )[:CANDIDATES_PER_DAY]

        results.append(
            DayCandidates(
                day_of_week=day["day_of_week"],
                meal_label=day["meal_label"],
                station_query=day["station_query"],
                station=station,
                per_meal_budget_cents=per_meal_budget_cents,
                candidates=spots,
                error=None if spots else "No spots found within budget near this station",
            )
        )

    return results
