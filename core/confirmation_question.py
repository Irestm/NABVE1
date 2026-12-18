from __future__ import annotations

from pathlib import Path
from typing import Any

from core.i18n import t
from core.system_messages import CONFIRMATION_QUESTIONS, DELETE_PATH_QUESTION


def confirmation_question(command: str, params: dict[str, Any], language: str | None = None) -> str | None:
    """The question to ask before a dangerous command, naming what it is
    about to touch; None when the command has no question of its own."""
    path = str(params.get("path") or "").strip()
    if command == "delete_folder" and path:
        return t(DELETE_PATH_QUESTION, language, path=_full_path(path))
    question = CONFIRMATION_QUESTIONS.get(command)
    return t(question, language) if question is not None else None


def _full_path(path: str) -> str:
    try:
        return str(Path(path).expanduser())
    except RuntimeError:
        return path
