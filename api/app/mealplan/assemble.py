"""Combine per-day candidates with (possibly partial) AI picks into the
final draft response: one entry per day that had candidates, falling
back to the top-ranked candidate for any day the AI didn't pick.
"""

from __future__ import annotations

from app.mealplan.candidates import DayCandidates
from app.mealplan.draft import MealPlanPick


def assemble_entries(
    day_candidates: list[DayCandidates], picks: list[MealPlanPick]
) -> tuple[list[dict], list[dict]]:
    """Return (entries, unresolved) for the draft response."""
    picks_by_day = {p.day_of_week: p for p in picks}

    entries: list[dict] = []
    unresolved: list[dict] = []

    for day in day_candidates:
        if not day.candidates:
            unresolved.append(
                {
                    "day_of_week": day.day_of_week,
                    "meal_label": day.meal_label,
                    "station_query": day.station_query,
                    "error": day.error,
                }
            )
            continue

        pick = picks_by_day.get(day.day_of_week)
        if pick is not None:
            spot = next(c for c in day.candidates if c["id"] == pick.spot_id)
            reason = pick.reason
            source = "ai"
        else:
            spot = day.candidates[0]
            reason = spot["reason"]
            source = "fallback_top_ranked"

        entries.append(
            {
                "day_of_week": day.day_of_week,
                "meal_label": day.meal_label,
                "station": day.station,
                "spot": spot,
                "reason": reason,
                "source": source,
            }
        )

    return entries, unresolved
