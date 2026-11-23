import pytest

from app.seed.osm_hours_coverage import match, meters_apart, similar_names


@pytest.mark.parametrize(
    ("city_name", "osm_name", "expected"),
    [
        ("SHAKE SHACK", "Shake Shack", True),
        ("MCDONALD'S", "McDonald's", True),
        ("LUCY'S", "The Lucy's Restaurant", True),
        ("44 & X", "44 and X", True),
        ("JOE'S PIZZA", "Joe's Pizza Broadway", True),
        # One name merely containing the other is a different business.
        ("PALMA", "The Aperitivo Di Palma Restaurant", False),
        # Sharing only a generic food word says nothing.
        ("PIZZA HUT", "Joe's Pizza", False),
        ("COTTI COFFEE", "Yanni's Coffee", False),
        ("GOLDEN WOK", "Golden Krust", False),
    ],
)
def test_similar_names(city_name: str, osm_name: str, expected: bool) -> None:
    assert similar_names(city_name, osm_name) is expected


def test_match_needs_both_a_similar_name_and_to_be_close() -> None:
    spot = {"name": "SHAKE SHACK", "cuisine": "Hamburgers", "lat": 40.7410, "lon": -73.9880}
    near_same = {"name": "Shake Shack", "lat": 40.7411, "lon": -73.9880, "hours": "Mo-Su 11:00-23:00"}
    far_same = {"name": "Shake Shack", "lat": 40.7500, "lon": -73.9880, "hours": "Mo-Su 10:00-22:00"}
    near_other = {"name": "Corner Laundromat", "lat": 40.7410, "lon": -73.9881, "hours": "24/7"}

    [(_, matched)] = match([spot], [far_same, near_other, near_same])
    assert matched is near_same
    assert meters_apart(spot["lat"], spot["lon"], far_same["lat"], far_same["lon"]) > 900

    [(_, unmatched)] = match([spot], [far_same, near_other])
    assert unmatched is None
