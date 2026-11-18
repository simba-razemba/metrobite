"""Turn a student's free-text food search into structured filters.

The proposal's plain-English search feature: a request like "halal under
$12 near Jay St, open late" becomes filters the student can review and
adjust before the actual database search runs. The LLM only extracts what
was said -- it never invents a station or searches the database itself.
"""

from __future__ import annotations

import anthropic
from pydantic import BaseModel, Field

MODEL = "claude-opus-5"

SYSTEM_PROMPT = (
    "You turn a student's plain-English food search into structured filters "
    "for MetroBite, an app that finds affordable food near NYC subway "
    "stations. Extract only what the student actually said - leave a field "
    "null or empty rather than guessing. Convert prices to whole US cents "
    "(e.g. '$10' -> 1000, 'under 8 dollars' -> 800)."
)


class SearchFilters(BaseModel):
    station_query: str | None = Field(
        default=None,
        description=(
            "The subway station name or area the student mentioned, "
            "verbatim, e.g. 'Union Square' or 'Jay St'. Null if none "
            "mentioned."
        ),
    )
    max_price_cents: int | None = Field(
        default=None,
        description="Maximum price in US cents the student is willing to pay, if mentioned.",
    )
    cuisine: str | None = Field(
        default=None,
        description="Cuisine type mentioned, e.g. 'vegan', 'halal', 'Mexican'. Null if none mentioned.",
    )
    dietary_tags: list[str] = Field(
        default_factory=list,
        description="Dietary requirements mentioned, e.g. ['vegan', 'halal', 'gluten-free'].",
    )


class AssistantNoAnswer(Exception):
    """Claude returned no usable structured answer (e.g. refusal or token limit)."""


def parse_query(client: anthropic.Anthropic, query: str) -> SearchFilters:
    """Turn free text into SearchFilters via Claude's structured output.

    Raises anthropic.APIError subclasses on request failure; callers decide
    whether to fall back to an unfiltered search or surface the error.
    """
    response = client.messages.parse(
        model=MODEL,
        # Thinking is on by default on this model and counts toward max_tokens,
        # so leave plenty of room; extraction is simple, so keep effort low.
        max_tokens=16000,
        output_config={"effort": "low"},
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": query}],
        output_format=SearchFilters,
    )
    if response.parsed_output is None:
        raise AssistantNoAnswer(f"no structured answer (stop_reason={response.stop_reason})")
    return response.parsed_output
