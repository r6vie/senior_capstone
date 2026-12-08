"""The interview without waits: a fixed first question asked at once, and the next Sweep questions written while
the member answers the one before (service.write_ahead). A question written ahead is asked only if it still fits
the answer that came in meanwhile (`still_fits`); otherwise a fresh one is written, as after any answer."""

import logging
import random
import re
from functools import cache
from typing import NamedTuple

from anthropic import transform_schema
from pydantic import BaseModel

from trove.ai.client import Claude, text_of
from trove.ai.prompts import load_prompt
from trove.interview.engine import SHORT_ANSWER_WORDS, Turn, _thin
from trove.interview.librarian import on_notes_model

logger = logging.getLogger(__name__)

# Questions written ahead are the Sweep's, where the next question doesn't need the last answer: the 2nd and 3rd.
WRITE_AHEAD_UNTIL = 3


class Opener(NamedTuple):
    key: str
    question: str
    topic: str
    # The area of life it opens, for the interviewer, so its next question opens another.
    area: str


_SECTION = re.compile(r"^## (\w+)\n(.*?)(?=^## |\Z)", re.MULTILINE | re.DOTALL)


# The bank's simpler question, asked after all three fixed first questions were skipped.
FALLBACK = "fallback"


@cache
def _bank() -> dict[str, Opener]:
    found = {}
    for key, body in _SECTION.findall(load_prompt("interview/first_questions")):
        fields = dict(line.split(": ", 1) for line in body.strip().splitlines() if ": " in line)
        found[key] = Opener(key, fields["Question"], fields["Topic"], fields["Area"])
    return found


def openers() -> dict[str, Opener]:
    """The fixed first questions, from the prompt-side bank (prompts/interview/first_questions.md)."""
    return {key: opener for key, opener in _bank().items() if key != FALLBACK}


def fixed(key: str | None) -> Opener | None:
    """Any question of the bank, the fallback included."""
    return _bank().get(key or "")


def pick() -> Opener:
    return random.choice(list(openers().values()))


def after_skip(shown: list[str]) -> Opener | None:
    """The fixed question asked when the member skips one, `shown` being those asked so far: another first
    question not yet shown, then the fallback. None once the fallback is shown too: the interviewer takes over."""
    left = [opener for key, opener in openers().items() if key not in shown]
    if left:
        return random.choice(left)
    return None if FALLBACK in shown else fixed(FALLBACK)


class _Fit(BaseModel):
    fits: bool
    reason: str


async def still_fits(claude: Claude, *, asked: str, answer: str, ahead: str) -> bool:
    """Whether the question written while the member answered `asked` can still follow `answer`. A skip keeps
    it (it opens other ground, which is what a skip asks for). A short or unsure answer ("nothing like that")
    never does: the next question has to take it in. Otherwise a quick look on the small model decides; if
    that look fails, a fresh question is written, never the one that may not fit."""
    if not answer.strip():
        return True
    if _thin(Turn(question=asked, answer=answer, phase="sweep")) or len(answer.split()) < SHORT_ANSWER_WORDS:
        return False
    content = (
        f"<last_question>\n{asked}\n</last_question>\n\n<answer>\n{answer.strip()}\n</answer>\n\n"
        f"<written_ahead>\n{ahead}\n</written_ahead>"
    )
    try:
        response = await on_notes_model(claude).create(
            max_tokens=2000,
            system=load_prompt("interview/ahead_check"),
            thinking={"type": "adaptive"},
            output_config={
                "effort": "low",
                "format": {"type": "json_schema", "schema": transform_schema(_Fit)},
            },
            messages=[{"role": "user", "content": content}],
        )
        fit = _Fit.model_validate_json(text_of(response))
    except Exception as error:  # Any failure: write a fresh question instead.
        logger.info("The written-ahead check failed (%s); writing a fresh question", type(error).__name__)
        return False
    return fit.fits
