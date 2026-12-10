"""Pydantic building blocks shared by every feature's request and response models."""

import unicodedata
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints


def _visible(value: str) -> str:
    # Zero-width and other format characters aren't stripped as whitespace, so text of only those would pass.
    if all(unicodedata.category(c) == "Cf" or c.isspace() for c in value):
        raise ValueError("Write something.")
    return value


NonEmptyText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1), AfterValidator(_visible)
]

# Characters that rewrite how the text around them is shown: bidi overrides and isolates. In a name or a title
# they can make it read as something else on the shelf, in emails and on a reader card.
_BIDI_CONTROLS = frozenset("\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")


def _one_line(value: str) -> str:
    # Control characters (NUL, tabs, line breaks) and bidi controls have no place in a single-line field. Joiners
    # stay: some scripts spell names with them.
    if any(unicodedata.category(c) in ("Cc", "Zl", "Zp") or c in _BIDI_CONTROLS for c in value):
        raise ValueError("Use letters, numbers and punctuation only.")
    return value


SingleLineText = Annotated[NonEmptyText, AfterValidator(_one_line)]


class RequestBody(BaseModel):
    """Base class for request bodies: reject unknown fields and wrong types instead of guessing."""

    model_config = ConfigDict(strict=True, extra="forbid")
