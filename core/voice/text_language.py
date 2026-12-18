from __future__ import annotations

import re

from core.voice.intent import interpret

_CYRILLIC = re.compile(r"[а-яёіїєґ]", re.IGNORECASE)
_LATIN = re.compile(r"[a-z]", re.IGNORECASE)
_UKRAINIAN_ONLY = re.compile(r"[іїєґ]", re.IGNORECASE)
_RUSSIAN_ONLY = re.compile(r"[ёыэъ]", re.IGNORECASE)


def detect_text_language(text: str, preferred: str) -> str:
    """Language of a typed message. `preferred` (the interface language)
    decides only when the letters and the known commands do not."""
    words = text.split()
    if words and _LATIN.match(words[0]) and interpret(text, "en") is not None:
        return "en"
    if _CYRILLIC.search(text) is None:
        return "en" if _LATIN.search(text) and len(words) > 1 else preferred
    if _UKRAINIAN_ONLY.search(text):
        return "uk"
    if _RUSSIAN_ONLY.search(text):
        return "ru"
    candidates: tuple[str, str] = ("uk", "ru") if preferred == "uk" else ("ru", "uk")
    return next((language for language in candidates if interpret(text, language) is not None), candidates[0])
