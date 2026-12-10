"""One cheap labelling pass over a finished interview, for the breadth and depth measures in grade.py. It reads
the transcript only, never the interviewer's own state, so interviewers with and without a map are measured
alike."""

from pathlib import Path

from anthropic import transform_schema
from pydantic import BaseModel, Field

from trove.ai.client import Claude, text_of
from trove.interview.engine import Turn

PROMPT = (Path(__file__).resolve().parent / "label.md").read_text(encoding="utf-8").strip()


class QuestionLabel(BaseModel):
    n: int
    thread: str
    life_area: str


class ThreadLabel(BaseModel):
    thread: str
    know_how: bool = Field(description="The member's answers on it give know-how another person could use.")


class Labels(BaseModel):
    questions: list[QuestionLabel]
    threads: list[ThreadLabel]


def _transcript(turns: list[Turn]) -> str:
    return "\n".join(
        f"Q{n}: {turn.question}\nA{n}: {turn.answer.strip() or '(skipped)'}"
        for n, turn in enumerate(turns, 1)
    )


async def label_threads(claude: Claude, turns: list[Turn]) -> Labels:
    if not turns:
        return Labels(questions=[], threads=[])
    response = await claude.create(
        max_tokens=4000,
        system=PROMPT,
        thinking={"type": "disabled"},
        output_config={
            "effort": "low",
            "format": {"type": "json_schema", "schema": transform_schema(Labels)},
        },
        messages=[{"role": "user", "content": f"<interview>\n{_transcript(turns)}\n</interview>"}],
    )
    return Labels.model_validate_json(text_of(response))
