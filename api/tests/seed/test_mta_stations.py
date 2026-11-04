from app.seed.mta_stations import transform_station

RAW_UNION_SQ = {
    "gtfs_stop_id": "635",
    "complex_id": "610",
    "stop_name": "14 St-Union Sq",
    "borough": "M",
    "daytime_routes": "N Q R W 4 5 6 L",
    "gtfs_latitude": "40.735736",
    "gtfs_longitude": "-73.990568",
}

RAW_ASTORIA = {
    "gtfs_stop_id": "R01",
    "complex_id": "1",
    "stop_name": "Astoria-Ditmars Blvd",
    "borough": "Q",
    "daytime_routes": "N W",
    "gtfs_latitude": "40.775036",
    "gtfs_longitude": "-73.912034",
}


def test_transform_station_maps_fields() -> None:
    result = transform_station(RAW_UNION_SQ)
    assert result == {
        "gtfs_stop_id": "635",
        "complex_id": "610",
        "name": "14 St-Union Sq",
        "lines": ["N", "Q", "R", "W", "4", "5", "6", "L"],
        "borough": "M",
        "latitude": 40.735736,
        "longitude": -73.990568,
    }


def test_transform_station_missing_coords_returns_none() -> None:
    raw = dict(RAW_UNION_SQ)
    del raw["gtfs_latitude"]
    assert transform_station(raw) is None


def test_transform_station_no_routes_gives_empty_lines() -> None:
    raw = dict(RAW_UNION_SQ)
    raw["daytime_routes"] = ""
    result = transform_station(raw)
    assert result is not None
    assert result["lines"] == []


def test_transform_station_rejects_non_manhattan() -> None:
    assert transform_station(RAW_ASTORIA) is None
