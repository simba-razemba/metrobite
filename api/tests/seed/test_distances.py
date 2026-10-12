import math

from app.seed.distances import compute_spot_station_links, haversine_meters, walk_minutes

# Union Square station vs. a point ~0.01 degrees latitude north,
# roughly 1.1 km away -- a convenient known-ish distance to sanity check.
UNION_SQUARE = (40.7359, -73.9906)
NEARBY = (40.7459, -73.9906)


def test_haversine_matches_known_approximation() -> None:
    meters = haversine_meters(*UNION_SQUARE, *NEARBY)
    assert math.isclose(meters, 1112, rel_tol=0.02)


def test_haversine_zero_for_same_point() -> None:
    assert haversine_meters(*UNION_SQUARE, *UNION_SQUARE) == 0


def test_walk_minutes_scales_with_distance() -> None:
    assert walk_minutes(80) == 1.0
    assert walk_minutes(160) == 2.0


def test_compute_spot_station_links_filters_by_max_distance() -> None:
    spots = [
        {"id": "spot-near", "latitude": UNION_SQUARE[0], "longitude": UNION_SQUARE[1]},
        {"id": "spot-far", "latitude": 40.8, "longitude": -73.95},
    ]
    stations = [{"id": "station-1", "latitude": UNION_SQUARE[0], "longitude": UNION_SQUARE[1]}]

    links = compute_spot_station_links(spots, stations, max_meters=500)

    assert len(links) == 1
    assert links[0]["spot_id"] == "spot-near"
    assert links[0]["station_id"] == "station-1"
    assert links[0]["meters"] == 0
    assert links[0]["walk_minutes"] == 0


def test_compute_spot_station_links_skips_spots_missing_coordinates() -> None:
    spots = [{"id": "spot-no-coords", "latitude": None, "longitude": None}]
    stations = [{"id": "station-1", "latitude": UNION_SQUARE[0], "longitude": UNION_SQUARE[1]}]

    assert compute_spot_station_links(spots, stations) == []
