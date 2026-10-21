from app.seed.hand_checked_prices import PRICES


def test_prices_are_positive_cents() -> None:
    assert all(isinstance(cents, int) and cents > 0 for cents in PRICES.values())


def test_names_are_uppercase() -> None:
    assert all(name == name.upper() for name in PRICES)


def test_no_duplicate_names() -> None:
    assert len(PRICES) == len(set(PRICES))
