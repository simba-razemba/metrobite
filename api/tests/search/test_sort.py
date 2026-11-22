from fastapi.testclient import TestClient

import app.main as main
from app.search.query import _price_sort_key


def _spot(price=None, estimate=None, walk=5.0):
    return {"typical_meal_price_cents": price, "estimated_price_cents": estimate, "walk_minutes": walk}


def test_price_sort_puts_known_and_estimated_prices_before_unpriced() -> None:
    spots = {
        "unpriced_close": _spot(walk=1),
        "estimate_7": _spot(estimate=700, walk=4),
        "real_5": _spot(price=500, walk=9),
        "real_7_closer": _spot(price=700, walk=2),
    }
    order = sorted(spots, key=lambda k: _price_sort_key(spots[k]))
    assert order == ["real_5", "real_7_closer", "estimate_7", "unpriced_close"]


def test_search_results_rejects_unknown_sort() -> None:
    overrides = main.app.dependency_overrides
    previous = overrides.get(main.get_db_connection)
    overrides[main.get_db_connection] = lambda: None
    try:
        response = TestClient(main.app).get(
            "/search/results", params={"station_query": "Union Sq", "sort": "random"}
        )
    finally:
        # Put back whatever another test module had installed.
        if previous is None:
            overrides.pop(main.get_db_connection, None)
        else:
            overrides[main.get_db_connection] = previous
    assert response.status_code == 422
