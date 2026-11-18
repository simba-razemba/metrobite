from app.search.query import DIETARY_MATCHES, normalize_dietary_tags


def test_normalize_dietary_tags_lowercases_maps_synonyms_and_dedupes() -> None:
    assert normalize_dietary_tags([" Vegan ", "plant-based", "Veggie", "HALAL", ""]) == [
        "vegan",
        "vegetarian",
        "halal",
    ]


def test_normalize_dietary_tags_handles_none() -> None:
    assert normalize_dietary_tags(None) == []


def test_vegetarian_includes_vegan_spots() -> None:
    assert "Vegan" in DIETARY_MATCHES["vegetarian"]["cuisines"]


def test_halal_is_never_inferred_from_cuisine_alone() -> None:
    assert DIETARY_MATCHES["halal"]["cuisines"] == []
