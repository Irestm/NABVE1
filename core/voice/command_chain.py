from __future__ import annotations

from collections.abc import Callable, Sequence

from core.voice.intent import Command

_GREEDY_COMMANDS: frozenset[str] = frozenset({"open_app", "close_app"})


def one_command(
    text: str, parts: Sequence[str], language: str, interpret: Callable[[str, str], Command | None]
) -> bool:
    """Whether the whole utterance is a single command despite its "и".
    Opening and closing take everything after the verb as the name, so they
    are split when every part is a command of its own."""
    whole = interpret(text, language)
    if whole is None:
        return False
    if whole.name not in _GREEDY_COMMANDS:
        return True
    return any(interpret(part, language) is None for part in parts)
