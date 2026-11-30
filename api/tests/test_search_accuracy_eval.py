"""Offline checks of the search-accuracy eval itself (no API calls)."""

from app.evals.search_accuracy import load_cases, score_case
from app.search.filters import SearchFilters


def test_there_are_exactly_50_well_formed_cases() -> None:
    cases = load_cases()
    assert len(cases) == 50
    assert len({c["query"] for c in cases}) == 50
    for case in cases:
        assert set(case) == {"query", "station", "max_price_cents", "food"}
        assert case["station"] is None or all(isinstance(s, str) for s in case["station"])
        assert case["max_price_cents"] is None or case["max_price_cents"] > 0
        assert all(group and all(isinstance(t, str) for t in group) for group in case["food"])


CASE = {
    "query": "vegan lunch under $10 near Union Square",
    "station": ["union square", "union sq"],
    "max_price_cents": 1000,
    "food": [["vegan"]],
}


def test_correct_filters_pass_whether_vegan_is_a_cuisine_or_a_tag() -> None:
    as_tag = SearchFilters(station_query="Union Square", max_price_cents=1000, dietary_tags=["vegan"])
    as_cuisine = SearchFilters(station_query="union sq", max_price_cents=1000, cuisine="Vegan")
    both = SearchFilters(station_query="Union Square", max_price_cents=1000, cuisine="vegan", dietary_tags=["vegan"])
    assert score_case(CASE, as_tag) == []
    assert score_case(CASE, as_cuisine) == []
    assert score_case(CASE, both) == []


def test_wrong_price_station_or_extra_filter_fails() -> None:
    wrong_price = SearchFilters(station_query="Union Square", max_price_cents=100, dietary_tags=["vegan"])
    wrong_station = SearchFilters(station_query="Times Sq", max_price_cents=1000, dietary_tags=["vegan"])
    extra = SearchFilters(station_query="Union Square", max_price_cents=1000, cuisine="lunch", dietary_tags=["vegan"])
    missing = SearchFilters(station_query="Union Square", max_price_cents=1000)
    assert any("price" in p for p in score_case(CASE, wrong_price))
    assert any("station" in p for p in score_case(CASE, wrong_station))
    assert any("unexpected 'lunch'" in p for p in score_case(CASE, extra))
    assert any("missing 'vegan'" in p for p in score_case(CASE, missing))


def test_no_station_expected_means_none_given() -> None:
    case = {"query": "pizza near me", "station": None, "max_price_cents": None, "food": [["pizza"]]}
    assert score_case(case, SearchFilters(cuisine="pizza")) == []
    assert score_case(case, SearchFilters(station_query="me", cuisine="pizza"))
