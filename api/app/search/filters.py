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
    "(e.g. '$10' -> 1000, 'under 8 dollars' -> 800, 'ten bucks' -> 1000).\n\n"
    "Food goes in two separate places. `cuisine` is the kind of food or dish "
    "the student names: a cuisine like Mexican or Indian, or a dish or item "
    "like pizza, bagels, salad, noodles, a smoothie or coffee. "
    "`dietary_tags` are dietary needs: vegan, vegetarian, halal, kosher, "
    "gluten-free, dairy-free and the like. Put each word in the one place it "
    "belongs, so 'vegan pizza' is cuisine 'pizza' with dietary_tags "
    "['vegan'], and 'vegan lunch' is no cuisine with dietary_tags ['vegan']. "
    "If two foods are named, use the main one as the cuisine. Meal times "
    "(breakfast, lunch, dinner), price words (cheap, affordable) and timing "
    "are not cuisines or dietary tags.\n\n"
    "Timing has its own two fields. Set `open_now` when the student wants "
    "somewhere open right now ('open now', 'still open', 'right now'). Set "
    "`open_late` when they want somewhere open late at night ('open late', "
    "'late night', 'after 10'). Leave both false otherwise."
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
        description=(
            "The kind of food or dish the student asked for, e.g. 'Mexican', "
            "'pizza', 'bagels', 'salad', 'noodles', 'coffee'. Not a dietary need "
            "(those go in dietary_tags) and not a meal time like 'lunch'. Null "
            "if no food was named."
        ),
    )
    dietary_tags: list[str] = Field(
        default_factory=list,
        description="Dietary needs mentioned, e.g. ['vegan'], ['halal', 'vegetarian'], ['gluten-free'].",
    )
    open_now: bool = Field(
        default=False,
        description="True if the student wants somewhere open right now.",
    )
    open_late: bool = Field(
        default=False,
        description="True if the student wants somewhere open late at night (until 10 PM or later).",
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
