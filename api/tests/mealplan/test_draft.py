from unittest.mock import MagicMock

from app.mealplan.candidates import DayCandidates
from app.mealplan.draft import MealPlanPick, MealPlanPicks, draft_meal_plan

STATION = {"id": "station-1", "name": "14 St-Union Sq"}
SPOT_A = {"id": "a", "name": "Spot A", "cuisine": "Pizza", "typical_meal_price_cents": 500}
SPOT_B = {"id": "b", "name": "Spot B", "cuisine": "Thai", "typical_meal_price_cents": 700}


def _day(day_of_week: int, candidates: list[dict]) -> DayCandidates:
    return DayCandidates(
        day_of_week=day_of_week,
        meal_label="Lunch",
        station_query="Union Sq",
        station=STATION,
        per_meal_budget_cents=1000,
        candidates=candidates,
    )


def test_skips_llm_call_when_no_days_have_candidates() -> None:
    mock_client = MagicMock()
    days = [_day(0, candidates=[])]

    picks = draft_meal_plan(mock_client, days)

    assert picks == []
    mock_client.messages.parse.assert_not_called()


def test_valid_pick_is_kept() -> None:
    mock_client = MagicMock()
    mock_client.messages.parse.return_value = MagicMock(
        parsed_output=MealPlanPicks(
            picks=[MealPlanPick(day_of_week=0, spot_id="a", reason="Cheapest option")]
        )
    )
    days = [_day(0, candidates=[SPOT_A, SPOT_B])]

    picks = draft_meal_plan(mock_client, days)

    assert len(picks) == 1
    assert picks[0].spot_id == "a"


def test_hallucinated_spot_id_is_dropped() -> None:
    mock_client = MagicMock()
    mock_client.messages.parse.return_value = MagicMock(
        parsed_output=MealPlanPicks(
            picks=[MealPlanPick(day_of_week=0, spot_id="not-a-real-id", reason="made up")]
        )
    )
    days = [_day(0, candidates=[SPOT_A, SPOT_B])]

    picks = draft_meal_plan(mock_client, days)

    assert picks == []


def test_pick_for_unrequested_day_is_dropped() -> None:
    mock_client = MagicMock()
    mock_client.messages.parse.return_value = MagicMock(
        parsed_output=MealPlanPicks(
            picks=[MealPlanPick(day_of_week=4, spot_id="a", reason="wrong day")]
        )
    )
    days = [_day(0, candidates=[SPOT_A])]

    picks = draft_meal_plan(mock_client, days)

    assert picks == []


def test_only_sends_days_with_candidates_to_the_model() -> None:
    mock_client = MagicMock()
    mock_client.messages.parse.return_value = MagicMock(
        parsed_output=MealPlanPicks(picks=[])
    )
    days = [_day(0, candidates=[SPOT_A]), _day(1, candidates=[])]

    draft_meal_plan(mock_client, days)

    _, kwargs = mock_client.messages.parse.call_args
    prompt = kwargs["messages"][0]["content"]
    assert "day_of_week=0" in prompt
    assert "day_of_week=1" not in prompt
