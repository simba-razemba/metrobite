from app.seed.mta_stations import transform_station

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
    result = transform_station(RAW_ASTORIA)
    assert result == {
        "gtfs_stop_id": "R01",
        "complex_id": "1",
        "name": "Astoria-Ditmars Blvd",
        "lines": ["N", "W"],
        "borough": "Q",
        "latitude": 40.775036,
        "longitude": -73.912034,
    }


def test_transform_station_missing_coords_returns_none() -> None:
    raw = dict(RAW_ASTORIA)
    del raw["gtfs_latitude"]
    assert transform_station(raw) is None


def test_transform_station_no_routes_gives_empty_lines() -> None:
    raw = dict(RAW_ASTORIA)
    raw["daytime_routes"] = ""
    result = transform_station(raw)
    assert result is not None
    assert result["lines"] == []
