"""Search-accuracy evaluation for the AI search assistant.

The proposal's success criterion: the assistant turns at least 45 of 50
plain-English requests (90%) into the right filters. This runs the 50 cases
in api/evals/search_cases.json through the real assistant
(app.search.filters.parse_query, the same code /search/parse uses) and
scores each one: the station, the price limit and the food terms (cuisine
and dietary tags together) all have to be right, and an extra filter the
student didn't ask for counts as wrong, since it would narrow the real
search.

Usage (from the api/ folder; needs ANTHROPIC_API_KEY, read from the
environment or api/.env):
    uv run python -m app.evals.search_accuracy

Writes every case's result to api/research/search_accuracy_<date>.csv.
Costs a few cents to under a dollar per full run.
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

from app.search.filters import MODEL, SearchFilters, parse_query

API_DIR = Path(__file__).resolve().parents[2]
CASES_FILE = API_DIR / "evals" / "search_cases.json"
TARGET = 0.9


def load_cases(path: Path = CASES_FILE) -> list[dict]:
    return json.loads(path.read_text())["cases"]


def _close(term: str, alternative: str) -> bool:
    """Same filter term, allowing extra words ("kosher deli" vs "deli")."""
    term, alternative = term.lower().strip(), alternative.lower().strip()
    if term == alternative:
        return True
    if alternative.isdigit():
        # A street number: "23" matches "23rd St", "23 St" or "W 23rd Street".
        return re.search(rf"(?<!\d){alternative}(?:st|nd|rd|th)?\b", term) is not None
    shorter, longer = sorted((term, alternative), key=len)
    return len(shorter) >= 3 and shorter in longer


def score_case(case: dict, filters: SearchFilters) -> list[str]:
    """Problems with these filters for this case; an empty list means it passed."""
    problems = []

    station = (filters.station_query or "").strip()
    if case["station"] is None:
        if station:
            problems.append(f"station: expected none, got {station!r}")
    elif not station:
        problems.append(f"station: expected one of {case['station']}, got none")
    elif not any(_close(station, alt) for alt in case["station"]):
        problems.append(f"station: expected one of {case['station']}, got {station!r}")

    if filters.max_price_cents != case["max_price_cents"]:
        problems.append(f"price: expected {case['max_price_cents']}, got {filters.max_price_cents}")

    terms = [t for t in [filters.cuisine, *filters.dietary_tags] if t and t.strip()]
    terms = list(dict.fromkeys(t.strip().lower() for t in terms))
    for group in case["food"]:
        if not any(_close(t, alt) for t in terms for alt in group):
            problems.append(f"food: missing {group[0]!r}")
    for field in ("open_now", "open_late"):
        expected = case.get(field, False)
        if getattr(filters, field) != expected:
            problems.append(f"{field}: expected {expected}, got {getattr(filters, field)}")

    allowed = [alt for group in case["food"] for alt in group] + case.get("allow", [])
    for term in terms:
        if not any(_close(term, alt) for alt in allowed):
            problems.append(f"food: unexpected {term!r}")
    return problems


def _load_api_key() -> None:
    if os.environ.get("ANTHROPIC_API_KEY"):
        return
    env_file = API_DIR / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and key.strip() == "ANTHROPIC_API_KEY" and value.strip():
                os.environ["ANTHROPIC_API_KEY"] = value.strip().strip('"').strip("'")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limit", type=int, help="only run the first N cases")
    args = parser.parse_args()

    _load_api_key()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set (or in api/.env)", file=sys.stderr)
        return 1

    cases = load_cases()[: args.limit]
    out = API_DIR / "research" / f"search_accuracy_{date.today().isoformat()}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    client = anthropic.Anthropic()
    print(f"Running {len(cases)} searches through the AI assistant ({MODEL})...\n")

    passed = 0
    started = time.time()
    with out.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["query", "passed", "station", "max_price_cents", "cuisine", "dietary_tags",
                         "open_now", "open_late", "problems"])
        for number, case in enumerate(cases, start=1):
            try:
                filters = parse_query(client, case["query"])
                problems = score_case(case, filters)
            except Exception as exc:  # an API error counts as a failed case
                filters, problems = SearchFilters(), [f"error: {exc}"[:200]]
            ok = not problems
            passed += ok
            writer.writerow([case["query"], ok, filters.station_query, filters.max_price_cents,
                             filters.cuisine, ", ".join(filters.dietary_tags), filters.open_now,
                             filters.open_late, "; ".join(problems)])
            mark = "PASS" if ok else "FAIL"
            print(f"[{number:2}] {mark}  {case['query']}")
            for problem in problems:
                print(f"            {problem}")

    total = len(cases)
    verdict = "MET" if passed / total >= TARGET else "NOT MET"
    print(f"\nResult: {passed}/{total} correct ({passed / total:.0%}). "
          f"Target is {TARGET:.0%} (45 of 50): {verdict}.")
    print(f"Time: {(time.time() - started) / 60:.1f} min. Details: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
