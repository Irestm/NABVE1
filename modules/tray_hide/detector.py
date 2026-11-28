from __future__ import annotations

from modules.tray_hide.config import DEFAULT_HIDE_PHRASES, DEFAULT_SHOW_PHRASES


def hide_phrases(custom_phrase: str | None) -> tuple[str, ...]:
    if not custom_phrase:
        return DEFAULT_HIDE_PHRASES
    return (*DEFAULT_HIDE_PHRASES, custom_phrase)


def show_phrases(custom_phrase: str | None) -> tuple[str, ...]:
    if not custom_phrase:
        return DEFAULT_SHOW_PHRASES
    return (*DEFAULT_SHOW_PHRASES, custom_phrase)
