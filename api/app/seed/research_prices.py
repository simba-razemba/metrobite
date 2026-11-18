"""Research real meal prices for unpriced spots with Claude + web search.

A *trial* tool: it reads unpriced spots from the database, asks Claude to
find each one's typical meal price on the web (the spot's own menu,
delivery listings, recent reviews), and writes what it found -- price,
confidence, source link -- to a CSV file for a person to review. It never
writes to the database; applying reviewed prices is a separate step.

It stops as soon as the estimated spend reaches --max-cost, and prints the
real cost per spot so the cost of covering every unpriced spot can be
projected before committing to it.

Usage (from the api/ folder):
    uv run python -m app.seed.research_prices --limit 100 --max-cost 6
    (add --model claude-sonnet-5-5 or claude-haiku-5-5 for a cheaper run)

Settings are read from the environment, falling back to api/.env and then
api/.env.production (which wins for DATABASE_URL, so the hosted database is
used): ANTHROPIC_API_KEY and DATABASE_URL.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import time
from datetime import date
from pathlib import Path

import anthropic
import psycopg
from pydantic import BaseModel, ValidationError

DEFAULT_MODEL = "claude-opus-5-5"

# List prices in USD per million tokens: input, output, cache read, cache write.
MODEL_PRICES = {
    "claude-opus-5-5": (4.00, 20.00, 0.20, 5.00),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 2.50),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
}
# Haiku has no server-side refusal fallback; the others use "default".
MODELS_WITH_FALLBACK = {"claude-opus-5-5", "claude-sonnet-5-5"}
WEB_SEARCH_COST = 10.00 / 1000

MAX_SEARCHES_PER_SPOT = 3
MAX_RESUMES = 3

API_DIR = Path(__file__).resolve().parents[2]

SYSTEM_PROMPT = """\
You research what a meal costs at one specific New York City food spot, for
MetroBite, an app that helps students find affordable food near subway
stations.

"Typical meal" means a representative order for one person: an entree,
bowl, combo or sandwich -- not the cheapest side, not a multi-course
splurge. For a pizza shop use two plain slices; for a coffee shop, a
standard drink plus a pastry; for a bakery or dessert shop, a typical
single purchase. Use current NYC prices, before tax and tip.

Search the spot's own website or menu, delivery or ordering listings, or
reviews from the last two years. Make sure the source is about THIS
business at THIS address (or a chain with standard pricing), not a
similarly named place.

Be honest. If you cannot find reliable pricing for this spot, return null
-- never guess from the cuisine or neighbourhood. If the spot appears to
have closed permanently, say so.

Finish your reply with a single JSON object on its own, and nothing after
it, with exactly these keys:
{"price_cents": integer or null,
 "confidence": "high" | "medium" | "low",
 "source_url": string or null,
 "appears_closed": true | false,
 "notes": "one short sentence: what the price is based on"}

Confidence: "high" = prices read from this spot's own current menu or an
ordering page; "medium" = recent reviews or a slightly older menu; "low" =
indirect or uncertain evidence.
"""


class PriceFinding(BaseModel):
    price_cents: int | None
    confidence: str
    source_url: str | None
    appears_closed: bool
    notes: str


def load_settings() -> None:
    """Fill missing env vars from api/.env, then api/.env.production."""
    file_values: dict[str, str] = {}
    for name in (".env", ".env.production"):
        path = API_DIR / name
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            file_values[key.strip()] = value.strip().strip('"').strip("'")
    for key in ("ANTHROPIC_API_KEY", "DATABASE_URL"):
        if not os.environ.get(key) and file_values.get(key):
            os.environ[key] = file_values[key]


def pick_spots(conn: psycopg.Connection, limit: int, seed: float) -> tuple[list[dict], int]:
    """A reproducible random sample of active spots with no known price."""
    with conn.cursor() as cur:
        cur.execute("select setseed(%s)", (seed,))
        cur.execute(
            """
            select fs.id, fs.name, fs.cuisine, fs.address,
                   est.low_cents, est.high_cents
            from public.food_spots fs
            left join public.cuisine_price_estimates est on est.cuisine = fs.cuisine
            where fs.status = 'active' and fs.typical_meal_price_cents is null
            order by random()
            limit %s
            """,
            (limit,),
        )
        rows = cur.fetchall()
        cur.execute(
            "select count(*) from public.food_spots"
            " where status = 'active' and typical_meal_price_cents is null"
        )
        total_unpriced = cur.fetchone()[0]
    spots = [
        {
            "id": str(r[0]),
            "name": r[1],
            "cuisine": r[2],
            "address": r[3],
            "estimate": f"${r[4] / 100:.0f}-${r[5] / 100:.0f}" if r[4] is not None else "",
        }
        for r in rows
    ]
    return spots, total_unpriced


def request_cost(usage, model: str) -> tuple[float, int]:
    """Estimated USD cost of one response (this script doesn't use caching,
    so the cache terms are normally zero)."""
    per_input, per_output, per_cache_read, per_cache_write = (
        price / 1_000_000 for price in MODEL_PRICES[model]
    )
    searches = 0
    server_tool_use = getattr(usage, "server_tool_use", None)
    if server_tool_use is not None:
        searches = getattr(server_tool_use, "web_search_requests", 0) or 0
    cost = (
        (usage.input_tokens or 0) * per_input
        + (usage.output_tokens or 0) * per_output
        + (getattr(usage, "cache_read_input_tokens", 0) or 0) * per_cache_read
        + (getattr(usage, "cache_creation_input_tokens", 0) or 0) * per_cache_write
        + searches * WEB_SEARCH_COST
    )
    return cost, searches


def parse_finding(text: str) -> PriceFinding:
    """The last {...} object in the reply."""
    for match in reversed(list(re.finditer(r"\{[^{}]*\}", text, re.S))):
        try:
            return PriceFinding.model_validate(json.loads(match.group(0)))
        except (json.JSONDecodeError, ValidationError):
            continue
    raise ValueError("no valid JSON result in reply")


def research_spot(
    client: anthropic.Anthropic, spot: dict, model: str
) -> tuple[PriceFinding, float, int]:
    question = (
        f"Spot: {spot['name']}\n"
        f"Cuisine (NYC health department category): {spot['cuisine'] or 'unknown'}\n"
        f"Address: {spot['address'] or 'unknown'}, Manhattan, New York, NY\n\n"
        "What does a typical meal cost here?"
    )
    messages: list = [{"role": "user", "content": question}]
    total_cost, total_searches = 0.0, 0
    # If the model declines a request, retry it on a fallback model.
    fallback = (
        {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
        if model in MODELS_WITH_FALLBACK
        else {}
    )
    for _ in range(MAX_RESUMES + 1):
        response = client.beta.messages.create(
            model=model,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            messages=messages,
            tools=[
                {
                    "type": "web_search_20260209",
                    "name": "web_search",
                    "max_uses": MAX_SEARCHES_PER_SPOT,
                    "user_location": {
                        "type": "approximate",
                        "city": "New York",
                        "region": "New York",
                        "country": "US",
                        "timezone": "America/New_York",
                    },
                }
            ],
            output_config={"effort": "medium"},
            **fallback,
        )
        cost, searches = request_cost(response.usage, model)
        total_cost += cost
        total_searches += searches
        if response.stop_reason == "pause_turn":
            # The server-side search loop paused; send the turn back to resume.
            messages = [messages[0], {"role": "assistant", "content": response.content}]
            continue
        if response.stop_reason == "refusal":
            raise ValueError("request declined")
        text = "".join(b.text for b in response.content if b.type == "text")
        return parse_finding(text), total_cost, total_searches
    raise ValueError("search did not finish")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limit", type=int, default=100, help="how many spots to research")
    parser.add_argument("--max-cost", type=float, default=6.0, help="stop once spend reaches this (USD)")
    parser.add_argument("--seed", type=float, default=0.42, help="sample seed (-1..1), for repeatable picks")
    parser.add_argument("--out", type=Path, default=None, help="CSV path (default: api/research/)")
    parser.add_argument("--model", choices=sorted(MODEL_PRICES), default=DEFAULT_MODEL,
                        help=f"Claude model to research with (default: {DEFAULT_MODEL})")
    args = parser.parse_args()

    load_settings()
    if not os.environ.get("ANTHROPIC_API_KEY") or not os.environ.get("DATABASE_URL"):
        print("ANTHROPIC_API_KEY and DATABASE_URL must be set (or in api/.env / api/.env.production)", file=sys.stderr)
        return 1

    out = args.out or API_DIR / "research" / f"price_research_{date.today().isoformat()}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)

    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        spots, total_unpriced = pick_spots(conn, args.limit, args.seed)
    print(f"Researching {len(spots)} of {total_unpriced:,} unpriced spots with {args.model} "
          f"(stopping at ${args.max_cost:.2f}). Results -> {out}\n")

    client = anthropic.Anthropic()
    fields = ["id", "name", "cuisine", "address", "estimate", "price_cents", "price",
              "confidence", "appears_closed", "source_url", "notes", "searches", "cost_usd", "error"]
    spent, done, found = 0.0, 0, 0
    by_confidence: dict[str, int] = {}
    started = time.time()
    with out.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for spot in spots:
            if spent >= args.max_cost:
                print(f"\nStopped: reached the ${args.max_cost:.2f} spending cap.")
                break
            row = {**spot}
            try:
                finding, cost, searches = research_spot(client, spot, args.model)
                row.update(
                    price_cents=finding.price_cents,
                    price=f"${finding.price_cents / 100:.2f}" if finding.price_cents is not None else "",
                    confidence=finding.confidence,
                    appears_closed=finding.appears_closed,
                    source_url=finding.source_url or "",
                    notes=finding.notes,
                    searches=searches,
                    cost_usd=f"{cost:.4f}",
                )
                spent += cost
                if finding.price_cents is not None:
                    found += 1
                    by_confidence[finding.confidence] = by_confidence.get(finding.confidence, 0) + 1
            except (anthropic.APIError, ValueError) as exc:
                row["error"] = str(exc)[:200]
            writer.writerow(row)
            f.flush()
            done += 1
            status = row.get("price") or ("error" if row.get("error") else "not found")
            print(f"[{done:3}/{len(spots)}] ${spent:6.2f}  {spot['name'][:40]:40}  {status}")

    if done:
        per_spot = spent / done
        print("\n--- Summary ---")
        print(f"Researched:        {done}")
        print(f"Price found:       {found} ({found / done:.0%})  by confidence: {by_confidence}")
        print(f"Actual cost:       ${spent:.2f}  (${per_spot:.3f} per spot)")
        print(f"Projected for all {total_unpriced:,} unpriced spots: ~${per_spot * total_unpriced:,.0f}")
        print(f"Time:              {(time.time() - started) / 60:.1f} min")
        print(f"Review the results in: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
