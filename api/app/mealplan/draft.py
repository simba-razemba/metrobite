"""Ask Claude to pick one spot per day from real, pre-fetched candidates.

Structured output constrains the shape of the response, but shape alone
doesn't stop the model from naming a spot_id it wasn't given -- so every
pick is validated against that day's actual candidate list before it's
trusted. A pick that fails validation is dropped, not silently kept.
"""

from __future__ import annotations

import anthropic
from pydantic import BaseModel, Field

from app.mealplan.candidates import DayCandidates
from app.search.scoring import format_estimate

MODEL = "claude-opus-5"

SYSTEM_PROMPT = (
    "You are drafting one week of lunches for a budget-conscious NYC "
    "student using MetroBite. For each day you are given a fixed list of "
    "real candidate restaurants near that day's subway station, already "
    "filtered to the student's budget. Pick exactly one candidate per day "
    "by its id. For the day_of_week field, echo back the exact day_of_week "
    "integer given for that day -- it is not the day's position in this "
    "list. Prefer variety -- avoid repeating the same restaurant on "
    "multiple days when other good options exist. Give a one-sentence "
    "reason for each pick (e.g. mentioning price, cuisine, or variety). "
    "You may only choose ids from the candidate list you were given for "
    "that day -- never invent a restaurant or an id."
)


class MealPlanPick(BaseModel):
    day_of_week: int = Field(description="0=Monday through 6=Sunday")
    spot_id: str = Field(description="Must be one of the candidate ids given for this day")
    reason: str = Field(description="One short sentence explaining the pick")


class MealPlanPicks(BaseModel):
    picks: list[MealPlanPick]


WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _format_candidates_prompt(days_with_candidates: list[DayCandidates]) -> str:
    # "Day {day_of_week}" alone is ambiguous: the model can read a bare "Day 1"
    # as "the first (only) day in this list" rather than the literal 0=Monday
    # index, and silently echo back 0 -- confirmed live, day_of_week=1 only,
    # only when it's the sole day in the prompt. Naming the weekday removes the
    # ambiguity instead of relying on validation to catch the wrong echo.
    day_blocks = []
    for day in days_with_candidates:
        budget = (
            f"${day.per_meal_budget_cents / 100:.2f}"
            if day.per_meal_budget_cents is not None
            else "no limit"
        )
        spot_lines = []
        for c in day.candidates:
            price = c.get("typical_meal_price_cents")
            low, high = c.get("estimated_price_low_cents"), c.get("estimated_price_high_cents")
            if price is not None:
                price_str = f"${price / 100:.2f}"
            elif low is not None and high is not None:
                price_str = f"estimated {format_estimate(low, high).removesuffix(' est.')}"
            else:
                price_str = "unknown"
            spot_lines.append(
                f"  - id={c['id']} name={c['name']!r} cuisine={c['cuisine']!r} price={price_str}"
            )
        day_blocks.append(
            f"day_of_week={day.day_of_week} ({WEEKDAY_NAMES[day.day_of_week]}, {day.meal_label}) "
            f"near {day.station['name']!r}, budget {budget}:\n" + "\n".join(spot_lines)
        )
    return "\n\n".join(day_blocks)


def draft_meal_plan(
    client: anthropic.Anthropic, day_candidates: list[DayCandidates]
) -> list[MealPlanPick]:
    """Return validated picks only -- one per day that actually has candidates."""
    days_with_candidates = [d for d in day_candidates if d.candidates]
    if not days_with_candidates:
        return []

    prompt = _format_candidates_prompt(days_with_candidates)
    response = client.messages.parse(
        model=MODEL,
        # Thinking is on by default on this model and counts toward max_tokens.
        max_tokens=16000,
        output_config={"effort": "low"},
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
        output_format=MealPlanPicks,
    )
    if response.parsed_output is None:
        # Refusal or token limit: let the caller fall back to top-ranked picks.
        return []

    valid_ids_by_day = {d.day_of_week: {c["id"] for c in d.candidates} for d in days_with_candidates}

    validated: list[MealPlanPick] = []
    for pick in response.parsed_output.picks:
        valid_ids = valid_ids_by_day.get(pick.day_of_week)
        if valid_ids is None or pick.spot_id not in valid_ids:
            continue
        validated.append(pick)

    return validated
