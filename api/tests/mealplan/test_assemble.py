from app.mealplan.assemble import assemble_entries
from app.mealplan.candidates import DayCandidates
from app.mealplan.draft import MealPlanPick

SPOT_A = {"id": "a", "name": "Spot A", "reason": "2-minute walk, $5"}
SPOT_B = {"id": "b", "name": "Spot B", "reason": "3-minute walk, $7"}
STATION = {"id": "station-1", "name": "14 St-Union Sq"}


def test_uses_ai_pick_when_present() -> None:
    days = [
        DayCandidates(
            day_of_week=0,
            meal_label="Lunch",
            station_query="Union Sq",
            station=STATION,
            per_meal_budget_cents=1000,
            candidates=[SPOT_A, SPOT_B],
        )
    ]
    picks = [MealPlanPick(day_of_week=0, spot_id="b", reason="Great variety pick")]

    entries, unresolved = assemble_entries(days, picks)

    assert unresolved == []
    assert len(entries) == 1
    assert entries[0]["spot"] == SPOT_B
    assert entries[0]["reason"] == "Great variety pick"
    assert entries[0]["source"] == "ai"


def test_falls_back_to_top_ranked_candidate_when_no_ai_pick() -> None:
    days = [
        DayCandidates(
            day_of_week=0,
            meal_label="Lunch",
            station_query="Union Sq",
            station=STATION,
            per_meal_budget_cents=1000,
            candidates=[SPOT_A, SPOT_B],
        )
    ]

    entries, unresolved = assemble_entries(days, picks=[])

    assert unresolved == []
    assert len(entries) == 1
    assert entries[0]["spot"] == SPOT_A  # first candidate = top ranked
    assert entries[0]["reason"] == SPOT_A["reason"]
    assert entries[0]["source"] == "fallback_top_ranked"


def test_day_with_no_candidates_goes_to_unresolved() -> None:
    days = [
        DayCandidates(
            day_of_week=2,
            meal_label="Lunch",
            station_query="Nonsense Station",
            station=None,
            per_meal_budget_cents=1000,
            candidates=[],
            error="No subway station matching 'Nonsense Station'",
        )
    ]

    entries, unresolved = assemble_entries(days, picks=[])

    assert entries == []
    assert len(unresolved) == 1
    assert unresolved[0]["day_of_week"] == 2
    assert "Nonsense Station" in unresolved[0]["error"]


def test_pick_for_wrong_day_is_ignored() -> None:
    days = [
        DayCandidates(
            day_of_week=0,
            meal_label="Lunch",
            station_query="Union Sq",
            station=STATION,
            per_meal_budget_cents=1000,
            candidates=[SPOT_A],
        )
    ]
    # A pick for a day that isn't in day_candidates at all.
    picks = [MealPlanPick(day_of_week=5, spot_id="a", reason="irrelevant")]

    entries, unresolved = assemble_entries(days, picks)

    assert len(entries) == 1
    assert entries[0]["source"] == "fallback_top_ranked"
