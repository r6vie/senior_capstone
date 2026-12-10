"""A person's own words, taken from a source: research notes in the Veale format, or a raw text.

Everything downstream works from `Material.passages` alone. Narration, headlines and what an article says
about the person never get this far, which is how the grounding rule holds for a source we didn't write.
"""

import copy
import re
from dataclasses import dataclass
from pathlib import Path

from anthropic import transform_schema
from pydantic import BaseModel, Field

from trove.ai.client import Claude, text_of
from trove.ai.prompts import load_prompt
from trove.ai.usage import cost_of
from trove.interview.engine import MAX_TOKENS, MIN_QUOTE_WORDS, _normalize

EXTRACT_MODEL = "claude-haiku-5-5"
EXTRACT_EFFORT = "low"
# An editor's cuts ("…") and additions ("[for our customers]") inside a quote aren't the person's words, so no
# grounding quote may cross one.
_EDITS = re.compile(r"\[[^\]]*\]|…|\.\.\.")


@dataclass
class Spend:
    """What one book's calls cost, so a run can say what a book costs."""

    dollars: float = 0.0
    calls: int = 0


async def ask[T: BaseModel](
    claude: Claude, prompt: str, content: str, shape: type[T], *, model: str, effort: str, spend: Spend
) -> T:
    """One structured call on the given model. The client's own model is the interview's; these steps each
    use the cheapest model that does them well."""
    # A copy on the step's model, so the client's own settings (the refusal fallback only some models take) follow it.
    moved = copy.copy(claude)
    moved.model = model
    response = await moved.create(
        max_tokens=MAX_TOKENS,
        system=load_prompt(prompt),
        thinking={"type": "adaptive"},
        output_config={
            "effort": effort,
            "format": {"type": "json_schema", "schema": transform_schema(shape)},
        },
        messages=[{"role": "user", "content": content}],
    )
    spend.dollars += cost_of(model, response.usage)
    spend.calls += 1
    return shape.model_validate_json(text_of(response))


class SourceInfo(BaseModel):
    title: str = ""
    url: str | None = None
    publication: str = ""
    year: int | None = None
    kind: str = ""


class Passage(BaseModel):
    # What the passage answers: our note, never the person's words.
    context: str = ""
    words: str
    source: int = 0

    def fragments(self) -> list[str]:
        """The stretches of their own words between an editor's cuts and additions, normalized."""
        return [_normalize(part) for part in _EDITS.split(self.words) if _normalize(part)]


class Material(BaseModel):
    key: str
    full_name: str
    # How the source ties them to CWRU, as it says it. The only fact about them that isn't in their words.
    cwru_stated: str | None = None
    # What the source says they do, in its words. Read for hidden search facts only, never for the book.
    what_they_do: str | None = None
    # What the source says about them in its own voice ("Acera grew to 150+ employees"). Never the book's: only
    # the about line may name what they built from it, and hidden search facts may read it (Josef, 2026-12-09).
    facts_stated: list[str] = Field(default_factory=list)
    sources: list[SourceInfo] = Field(default_factory=list)
    passages: list[Passage] = Field(default_factory=list)

    def own_words(self) -> int:
        return sum(len(passage.words.split()) for passage in self.passages)

    def find(self, quote: str) -> int | None:
        """The passage a quote is copied from, word for word inside one fragment, or None."""
        needle = _normalize(quote)
        if len(needle.split()) < MIN_QUOTE_WORDS:
            return None
        for number, passage in enumerate(self.passages):
            if any(needle in fragment for fragment in passage.fragments()):
                return number
        return None


_QUOTE_LINE = re.compile(r"^\d+\.\s*\[(?P<context>[^\]]*)\]\s*(?P<words>.+?)\s*$")
_FIELD = re.compile(r"^- (?P<name>[^:]+):\s*(?P<value>.*)$")
_YEAR = re.compile(r"\b(19|20)\d{2}\b")


def _unquote(text: str) -> str:
    text = text.strip()
    if text[:1] in '"“' and text[-1:] in '"”':
        text = text[1:-1]
    # A trailing comma or full stop the note kept from the sentence around the quote: "…,"
    return text.strip().rstrip(",").strip()


def _publication(value: str) -> tuple[str, int | None]:
    """ "Case Alumnus (Case Alumni Association), January 2024" -> ("Case Alumnus", 2024)."""
    # A year in brackets is a note about the source ("undated here; after the 2019 sale"), not its date.
    plain = re.sub(r"\s*\([^)]*\)", "", value)
    years = [int(match.group(0)) for match in _YEAR.finditer(plain)]
    name = plain.split(",")[0].strip()
    return name, years[-1] if years else None


def parse_notes(path: Path) -> Material:
    """Read one person's research notes (docs/notes/veale-alumni/sources/<key>.md on the sources branch). Only the
    numbered quotes under "### Quotes" are their words; "Facts stated about them" and the chapter ideas are ours."""
    material = Material(key=path.stem, full_name="")
    in_quotes = in_facts = False
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.rstrip()
        if line.startswith("# ") and not material.full_name:
            material.full_name = line[2:].strip()
        elif line.startswith("## "):
            in_quotes = in_facts = False
            if re.match(r"## (source|additional source)", line.casefold()):
                title = line.split(":", 1)[1].strip() if ":" in line else ""
                material.sources.append(SourceInfo(title=title))
        elif line.startswith("### "):
            in_quotes = "quotes" in line.casefold() and bool(material.sources)
            in_facts = "facts stated" in line.casefold()
        elif in_facts and line.startswith("- ") and line[2:].strip():
            material.facts_stated.append(line[2:].strip())
        elif in_quotes and (match := _QUOTE_LINE.match(line)):
            words = _unquote(match.group("words"))
            if words:
                material.passages.append(
                    Passage(
                        context=match.group("context").removeprefix("context:").strip(),
                        words=words,
                        source=len(material.sources) - 1,
                    )
                )
        elif match := _FIELD.match(line):
            name, value = match.group("name").strip().casefold(), match.group("value").strip()
            if name == "cwru tie" and not material.sources:
                material.cwru_stated = value or None
            elif name == "what they do" and not material.sources:
                material.what_they_do = value or None
            elif material.sources and name == "url":
                material.sources[-1].url = value or None
            elif material.sources and name.startswith("publication"):
                material.sources[-1].publication, material.sources[-1].year = _publication(value)
            elif material.sources and name == "type":
                material.sources[-1].kind = value
    return material


def since(material: Material, year: int) -> Material:
    """Only the sources from `year` on, and their words. An undated source counts as recent (Josef, 2026-12-09)."""
    kept = [n for n, source in enumerate(material.sources) if source.year is None or source.year >= year]
    renumber = {old: new for new, old in enumerate(kept)}
    return material.model_copy(
        update={
            "sources": [material.sources[n] for n in kept],
            "passages": [
                p.model_copy(update={"source": renumber[p.source]})
                for p in material.passages
                if p.source in renumber
            ],
        }
    )


class _Extracted(BaseModel):
    class Found(BaseModel):
        context: str
        words: str

    passages: list[Found]


async def extract(
    claude: Claude,
    *,
    key: str,
    full_name: str,
    text: str,
    info: SourceInfo,
    spend: Spend,
    cwru_stated: str | None = None,
) -> Material:
    """The person's own words from a raw source (a pasted transcript or article), for a later "upload a talk".
    Haiku picks them out; code keeps only passages that are really in the text, word for word."""
    found = await ask(
        claude,
        "talks/extract",
        f"<person>{full_name}</person>\n\n<source>\n{text}\n</source>",
        _Extracted,
        model=EXTRACT_MODEL,
        effort=EXTRACT_EFFORT,
        spend=spend,
    )
    whole = _normalize(text)
    passages = [
        Passage(context=item.context, words=item.words.strip())
        for item in found.passages
        if len(_normalize(item.words).split()) >= MIN_QUOTE_WORDS and _normalize(item.words) in whole
    ]
    return Material(key=key, full_name=full_name, cwru_stated=cwru_stated, sources=[info], passages=passages)
