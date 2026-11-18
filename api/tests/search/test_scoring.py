from app.search.scoring import rank_spots, score_spot


def test_closer_spot_scores_higher_all_else_equal() -> None:
    close = score_spot(
        spot_id="close", walk_minutes=2, price_cents=800, health_grade="A", favorites_count=5
    )
    far = score_spot(
        spot_id="far", walk_minutes=15, price_cents=800, health_grade="A", favorites_count=5
    )
    assert close.score > far.score


def test_cheaper_spot_scores_higher_all_else_equal() -> None:
    cheap = score_spot(
        spot_id="cheap", walk_minutes=5, price_cents=500, health_grade="A", favorites_count=5
    )
    pricey = score_spot(
        spot_id="pricey", walk_minutes=5, price_cents=1400, health_grade="A", favorites_count=5
    )
    assert cheap.score > pricey.score


def test_better_grade_scores_higher_all_else_equal() -> None:
    a_grade = score_spot(
        spot_id="a", walk_minutes=5, price_cents=800, health_grade="A", favorites_count=5
    )
    c_grade = score_spot(
        spot_id="c", walk_minutes=5, price_cents=800, health_grade="C", favorites_count=5
    )
    assert a_grade.score > c_grade.score


def test_unknown_price_is_neutral_not_penalized_to_zero() -> None:
    known_cheap = score_spot(
        spot_id="known", walk_minutes=5, price_cents=200, health_grade=None, favorites_count=0
    )
    unknown = score_spot(
        spot_id="unknown", walk_minutes=5, price_cents=None, health_grade=None, favorites_count=0
    )
    expensive_known = score_spot(
        spot_id="expensive",
        walk_minutes=5,
        price_cents=1500,
        health_grade=None,
        favorites_count=0,
    )
    assert known_cheap.score > unknown.score > expensive_known.score


def test_reason_includes_walk_price_and_favorites() -> None:
    result = score_spot(
        spot_id="s1", walk_minutes=4.2, price_cents=800, health_grade="A", favorites_count=12
    )
    assert result.reason == "4-minute walk, $8, saved by 12 students"


def test_reason_omits_favorites_when_zero() -> None:
    result = score_spot(
        spot_id="s1", walk_minutes=3, price_cents=950, health_grade="B", favorites_count=0
    )
    assert "saved by" not in result.reason
    assert result.reason == "3-minute walk, $9.50"


def test_rank_spots_sorts_best_first() -> None:
    spots = [
        {
            "spot_id": "far-cheap",
            "walk_minutes": 18,
            "price_cents": 300,
            "health_grade": "A",
            "favorites_count": 0,
        },
        {
            "spot_id": "near-pricey",
            "walk_minutes": 1,
            "price_cents": 1400,
            "health_grade": "A",
            "favorites_count": 0,
        },
    ]
    ranked = rank_spots(spots)
    assert [r.spot_id for r in ranked] == ["near-pricey", "far-cheap"]


def test_estimated_price_is_used_for_ranking_and_shown_as_a_range() -> None:
    from app.search.scoring import score_spot

    estimated = score_spot(
        spot_id="e",
        walk_minutes=5,
        price_cents=None,
        health_grade="A",
        favorites_count=0,
        estimated_price_cents=500,
        estimated_range=(450, 1550),
    )
    unknown = score_spot(
        spot_id="u", walk_minutes=5, price_cents=None, health_grade="A", favorites_count=0
    )
    assert estimated.reason == "5-minute walk, $5–$16 est."
    # A cheap estimate ranks above a spot whose price is completely unknown.
    assert estimated.score > unknown.score


def test_real_price_wins_over_estimate() -> None:
    from app.search.scoring import score_spot

    spot = score_spot(
        spot_id="r",
        walk_minutes=2,
        price_cents=800,
        health_grade=None,
        favorites_count=0,
        estimated_price_cents=1500,
        estimated_range=(1000, 2000),
    )
    assert spot.reason == "2-minute walk, $8"
