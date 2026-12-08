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


class RequestBody(BaseModel):
    """Base class for request bodies: reject unknown fields and wrong types instead of guessing."""

    model_config = ConfigDict(strict=True, extra="forbid")
