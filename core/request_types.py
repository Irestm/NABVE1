from __future__ import annotations

from typing import Annotated

from pydantic import BeforeValidator, Field

MAX_ROW_ID = 2**63 - 1

RowId = Annotated[int, Field(ge=0, le=MAX_ROW_ID)]


def _whole_characters(text: object) -> object:
    if not isinstance(text, str):
        return text
    return text.encode("utf-16", "surrogatepass").decode("utf-16", "replace")


CleanText = Annotated[str, BeforeValidator(_whole_characters)]
