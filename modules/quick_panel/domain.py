from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Pin:
    id: str
    title: str
    icon: str | None = None
