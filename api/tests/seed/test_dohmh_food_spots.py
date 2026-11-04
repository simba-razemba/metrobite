from app.seed.dohmh_food_spots import transform_spot

RAW_VALID = {
    "camis": "50086804",
    "dba": "The Row Harlem",
    "boro": "Manhattan",
    "building": "2374",
    "street": "ADAM CLAYTON POWELL JR BOULEVARD",
    "cuisine_description": "American",
    "grade": "A",
    "latitude": "40.807906549933",
    "longitude": "-73.960267998898",
}


def test_transform_spot_maps_fields() -> None:
    result = transform_spot(RAW_VALID)
    assert result is not None
    assert result["dohmh_camis"] == "50086804"
    assert result["name"] == "The Row Harlem"
    assert result["address"] == "2374 ADAM CLAYTON POWELL JR BOULEVARD"
    assert result["price_source"] == "unknown"
    assert result["typical_meal_price_cents"] is None
    assert result["health_grade"] == "A"
    assert result["status"] == "active"


def test_transform_spot_rejects_zero_coordinates() -> None:
    raw = dict(RAW_VALID, latitude="0", longitude="0")
    assert transform_spot(raw) is None


def test_transform_spot_rejects_coordinates_outside_nyc() -> None:
    # Well north of the Bronx (around White Plains, NY) -- a bad
    # geocode that slipped through the DOHMH dataset.
    raw = dict(RAW_VALID, latitude="41.05", longitude="-73.90")
    assert transform_spot(raw) is None


def test_transform_spot_rejects_missing_name() -> None:
    raw = dict(RAW_VALID)
    del raw["dba"]
    assert transform_spot(raw) is None


def test_transform_spot_rejects_coordinates_outside_manhattan() -> None:
    # Jackson Heights, Queens -- well east of the tight Manhattan
    # bounding box, even though boro-filtering happens server-side via
    # $where too.
    raw = dict(RAW_VALID, latitude="40.7526", longitude="-73.8820")
    assert transform_spot(raw) is None
