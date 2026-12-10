"""Search facts read from text about a person: their résumé, their own interview answers, or notes on a public
interview (trove/talks). The facts are hidden: found by search, never shown to readers or the author (Josef,
2026-12-09; discovery/facts.py). Nothing read here ever goes into a book.
"""

import copy

from anthropic import transform_schema

from trove.ai.client import Claude, text_of
from trove.ai.prompts import load_prompt
from trove.ai.usage import cost_of
from trove.discovery.facts import Facts

FACTS_MODEL = "claude-haiku-5-5"
FACTS_EFFORT = "low"
MAX_TOKENS = 4000


async def read_facts(claude: Claude, text: str, *, kind: str) -> tuple[Facts, float]:
    """The facts `text` plainly states, and what reading it cost. `kind` says what the text is ("a résumé",
    "their interview answers"), so the model reads it right."""
    if not text.strip():
        return Facts(), 0.0
    moved = copy.copy(claude)
    moved.model = FACTS_MODEL
    response = await moved.create(
        max_tokens=MAX_TOKENS,
        system=load_prompt("interview/facts"),
        output_config={
            "effort": FACTS_EFFORT,
            "format": {"type": "json_schema", "schema": transform_schema(Facts)},
        },
        messages=[{"role": "user", "content": f'<text kind="{kind}">\n{text}\n</text>'}],
    )
    return Facts.model_validate_json(text_of(response)), cost_of(FACTS_MODEL, response.usage)
