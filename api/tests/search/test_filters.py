from unittest.mock import MagicMock

from app.search.filters import SearchFilters, parse_query, MODEL


def test_parse_query_calls_claude_with_structured_output() -> None:
    expected = SearchFilters(
        station_query="Union Square",
        max_price_cents=1000,
        cuisine="vegan",
        dietary_tags=["vegan"],
    )
    mock_client = MagicMock()
    mock_client.messages.parse.return_value = MagicMock(parsed_output=expected)

    result = parse_query(mock_client, "vegan lunch under $10 near Union Square")

    assert result == expected
    mock_client.messages.parse.assert_called_once()
    _, kwargs = mock_client.messages.parse.call_args
    assert kwargs["model"] == MODEL
    assert kwargs["output_format"] is SearchFilters
    assert kwargs["messages"] == [
        {"role": "user", "content": "vegan lunch under $10 near Union Square"}
    ]


def test_search_filters_defaults_to_empty() -> None:
    filters = SearchFilters()
    assert filters.station_query is None
    assert filters.max_price_cents is None
    assert filters.cuisine is None
    assert filters.dietary_tags == []
