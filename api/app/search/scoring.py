"""Rank food spots by walking distance, price, health grade, and how many
students saved them. Each result gets a short human-readable reason, e.g.
"4-minute walk, $8, saved by 12 students" -- the proposal's requirement
that it's clear why a spot ranked where it did.

Pure functions, no I/O, so the ranking logic is easy to unit test
independent of the database.
"""

from __future__ import annotations

from dataclasses import dataclass

# Weights sum to 1.0. Distance matters most (the whole point of the app is
# "near this station"); price next; health grade and popularity are
# tie-breakers.
WEIGHT_DISTANCE = 0.40
WEIGHT_PRICE = 0.25
WEIGHT_GRADE = 0.20
WEIGHT_POPULARITY = 0.15

# A walk at or beyond this length scores 0 on the distance component.
MAX_SCORED_WALK_MINUTES = 20.0
# A price at or above this caps out the price component at its floor.
PRICE_SCORE_CEILING_CENTS = 1500
# Favorites beyond this stop adding to the popularity component.
POPULARITY_SATURATION_COUNT = 20

GRADE_SCORES = {"A": 1.0, "B": 0.6, "C": 0.3}
UNKNOWN_GRADE_SCORE = 0.4


@dataclass(frozen=True)
class RankedSpot:
    spot_id: str
    score: float
    reason: str


def _distance_score(walk_minutes: float) -> float:
    return max(0.0, 1.0 - walk_minutes / MAX_SCORED_WALK_MINUTES)


def _price_score(price_cents: int | None) -> float:
    if price_cents is None:
        return 0.5  # neutral: unknown price is neither rewarded nor punished
    return max(0.0, 1.0 - price_cents / PRICE_SCORE_CEILING_CENTS)


def _grade_score(health_grade: str | None) -> float:
    if health_grade is None:
        return UNKNOWN_GRADE_SCORE
    return GRADE_SCORES.get(health_grade, UNKNOWN_GRADE_SCORE)


def _popularity_score(favorites_count: int) -> float:
    return min(favorites_count / POPULARITY_SATURATION_COUNT, 1.0)


def _format_price(price_cents: int | None) -> str:
    if price_cents is None:
        return "price unknown"
    dollars = price_cents / 100
    if dollars == int(dollars):
        return f"${int(dollars)}"
    return f"${dollars:.2f}"


def format_estimate(low_cents: int, high_cents: int) -> str:
    """An estimated range in whole dollars, e.g. "$7–$16 est."."""
    return f"${_whole_dollars(low_cents)}–${_whole_dollars(high_cents)} est."


def _whole_dollars(cents: int) -> int:
    """Round half up ($4.50 -> $5), matching how the website rounds."""
    return int(cents / 100 + 0.5)


def _format_reason(
    walk_minutes: float,
    price_cents: int | None,
    favorites_count: int,
    estimated_range: tuple[int, int] | None = None,
) -> str:
    walk_part = f"{round(walk_minutes)}-minute walk"
    if price_cents is None and estimated_range is not None:
        price_part = format_estimate(*estimated_range)
    else:
        price_part = _format_price(price_cents)
    if favorites_count > 0:
        saved_part = f"saved by {favorites_count} student{'s' if favorites_count != 1 else ''}"
        return f"{walk_part}, {price_part}, {saved_part}"
    return f"{walk_part}, {price_part}"


def score_spot(
    *,
    spot_id: str,
    walk_minutes: float,
    price_cents: int | None,
    health_grade: str | None,
    favorites_count: int,
    estimated_price_cents: int | None = None,
    estimated_range: tuple[int, int] | None = None,
) -> RankedSpot:
    # A real price always wins; otherwise rank by the estimate's typical
    # price so estimated spots compare fairly with priced ones.
    scoring_price = price_cents if price_cents is not None else estimated_price_cents
    score = (
        WEIGHT_DISTANCE * _distance_score(walk_minutes)
        + WEIGHT_PRICE * _price_score(scoring_price)
        + WEIGHT_GRADE * _grade_score(health_grade)
        + WEIGHT_POPULARITY * _popularity_score(favorites_count)
    )
    reason = _format_reason(walk_minutes, price_cents, favorites_count, estimated_range)
    return RankedSpot(spot_id=spot_id, score=score, reason=reason)


def rank_spots(spots: list[dict]) -> list[RankedSpot]:
    """Score a list of spot dicts (each with the score_spot kwargs as keys)
    and return them sorted best-first."""
    ranked = [score_spot(**spot) for spot in spots]
    return sorted(ranked, key=lambda r: r.score, reverse=True)
