from __future__ import annotations

from typing import TypeVar

_T = TypeVar("_T")


def require_persisted(value: _T | None, field_name: str) -> _T:
    if value is None:
        raise RuntimeError(f"Persisted record is missing {field_name}")
    return value
