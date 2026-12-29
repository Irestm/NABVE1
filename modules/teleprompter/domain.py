from __future__ import annotations

from dataclasses import dataclass


class TeleprompterError(ValueError):
    pass


class ScriptNotFoundError(TeleprompterError):
    pass


@dataclass(frozen=True)
class Script:
    id: int
    title: str
    content: str
    updated_at: str


@dataclass(frozen=True)
class ScriptSummary:
    id: int
    title: str
    updated_at: str


@dataclass(frozen=True)
class ImportedText:
    title: str
    content: str
