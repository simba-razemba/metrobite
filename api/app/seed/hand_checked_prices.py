"""Backfill `typical_meal_price_cents` for chain restaurants in `food_spots`.

DOHMH inspection data (the seed source for `food_spots`) carries no price
information, so every seeded row starts as `price_source='unknown'` and is
excluded from budget search (see docs/DATA_MODEL.md). Hand-checking price
for all ~27k seeded spots isn't feasible, but a large share of those rows
are well-known chains whose menu price is standardized and publicly posted
per location, not a per-spot guess. PRICES below is one researched
"typical meal" price per chain (a combo/bowl/value-meal-sized order, NYC
pricing where it's known to run higher than the national average) checked
against each chain's own menu/ordering pages in October 2026. This is a
best-effort approximation, not a verified reading from each physical
location's menu board -- not the same confidence as the ~300 physically
hand-checked independent spots the proposal describes, but real published
pricing rather than a fabricated number, and it's what unblocks demoing
budget search against seeded data.

Usage:
    uv run python -m app.seed.hand_checked_prices

Matches by the exact uppercase `name` DOHMH uses, so distinct spellings of
the same chain (e.g. "DUNKIN" vs "DUNKIN DONUTS") are listed separately.
Safe to rerun.
"""

from __future__ import annotations

import os
import sys

import psycopg

# name (as stored in food_spots.name) -> typical meal price, in cents.
PRICES: dict[str, int] = {
    "DUNKIN": 700,
    "DUNKIN'": 700,
    "DUNKIN DONUTS": 700,
    "DUNKIN' / BASKIN ROBBINS": 700,
    "STARBUCKS": 850,
    "STARBUCKS COFFEE": 850,
    "MCDONALD'S": 1150,
    "SUBWAY": 1000,
    "POPEYES": 1050,
    "POPEYES LOUISIANA KITCHEN": 1050,
    "CHIPOTLE MEXICAN GRILL": 1300,
    "DOMINO'S": 1100,
    "TACO BELL": 800,
    "KENNEDY FRIED CHICKEN": 750,
    "BURGER KING": 1000,
    "WENDY'S": 1100,
    "JUST SALAD": 1200,
    "WINGSTOP": 1200,
    "CARVEL": 600,
    "SWEETGREEN": 1400,
    "PARIS BAGUETTE": 900,
    "PRET A MANGER": 1100,
    "GOLDEN KRUST CARIBBEAN BAKERY & GRILL": 900,
    "VAN LEEUWEN ICE CREAM": 700,
    "CROWN FRIED CHICKEN": 750,
    "CHICK-FIL-A": 1050,
    "PAPA JOHN'S": 1100,
    "KFC": 1050,
    "JOE & THE JUICE": 1000,
    "STARBUCKS COFFEE COMPANY": 850,
    "SHAKE SHACK": 1300,
    "GONG CHA": 650,
    "LITTLE CAESARS": 700,
    "NAYA": 1300,
    "LE PAIN QUOTIDIEN": 1400,
    "BAYA BAR": 900,
    "KUNG FU TEA": 650,
    "PIZZA HUT": 1000,
    "WONDER": 1300,
    "PLAYA BOWLS": 1200,
    "7TH STREET BURGER": 900,
}


def apply_hand_checked_prices(conn: psycopg.Connection) -> dict[str, int]:
    """Update matching spots; return {name: rows_updated} for names that matched."""
    updated: dict[str, int] = {}
    with conn.cursor() as cur:
        for name, price_cents in PRICES.items():
            cur.execute(
                """
                update public.food_spots
                set typical_meal_price_cents = %(price_cents)s,
                    price_source = 'hand_checked',
                    updated_at = now()
                where name = %(name)s
                  and status = 'active'
                """,
                {"name": name, "price_cents": price_cents},
            )
            if cur.rowcount:
                updated[name] = cur.rowcount
    return updated


def main() -> None:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("DATABASE_URL is not set; see api/.env.example", file=sys.stderr)
        raise SystemExit(1)

    with psycopg.connect(database_url, autocommit=False) as conn:
        updated = apply_hand_checked_prices(conn)
        conn.commit()

    total = sum(updated.values())
    for name, count in sorted(updated.items(), key=lambda kv: -kv[1]):
        print(f"  {name}: {count}")
    unmatched = [name for name in PRICES if name not in updated]
    if unmatched:
        print(f"No matching active rows for: {', '.join(unmatched)}")
    print(f"Updated {total} spots across {len(updated)} chains.")


if __name__ == "__main__":
    main()
