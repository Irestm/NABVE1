from __future__ import annotations

from collections.abc import Sequence
from difflib import SequenceMatcher

from modules.app_catalog.domain import InstalledApp

_CYRILLIC_TO_LATIN: dict[str, str] = {
    "а": "a",
    "б": "b",
    "в": "v",
    "г": "g",
    "д": "d",
    "е": "e",
    "ё": "e",
    "ж": "zh",
    "з": "z",
    "и": "i",
    "й": "y",
    "к": "k",
    "л": "l",
    "м": "m",
    "н": "n",
    "о": "o",
    "п": "p",
    "р": "r",
    "с": "s",
    "т": "t",
    "у": "u",
    "ф": "f",
    "х": "kh",
    "ц": "ts",
    "ч": "ch",
    "ш": "sh",
    "щ": "sch",
    "ъ": "",
    "ы": "y",
    "ь": "",
    "э": "e",
    "ю": "yu",
    "я": "ya",
}

_MIN_USEFUL_SCORE = 0.3
_SAME_NAME_SCORE = 0.75


def transliterate(text: str) -> str:
    return "".join(_CYRILLIC_TO_LATIN.get(char, char) for char in text.lower())


def _similarity(query: str, app: InstalledApp) -> float:
    candidate = app.display_name.lower()
    return max(
        SequenceMatcher(None, query, candidate).ratio(),
        SequenceMatcher(None, transliterate(query), candidate).ratio(),
    )


def same_name_app(query: str, apps: Sequence[InstalledApp]) -> tuple[InstalledApp, float] | None:
    """The app whose name sounds almost the same ("калькулятор" is
    "Calculator"), for when no model could tell. Bare executables from PATH
    are left out: too many of them, and some are unsafe to start by guess."""
    normalized = query.strip().lower()
    scored = [(_similarity(normalized, app), app) for app in apps if app.source != "path"]
    score, app = max(scored, key=lambda pair: pair[0], default=(0.0, None))
    return (app, score) if app is not None and score >= _SAME_NAME_SCORE else None


def shortlist_candidates(query: str, apps: Sequence[InstalledApp], limit: int = 15) -> list[InstalledApp]:
    """Cheaply narrows potentially hundreds of installed apps down to the
    `limit` most plausible matches for `query`, before any of them are sent
    to an AI adapter — necessary both for prompt size and, more importantly,
    so a single "open X" doesn't leak the user's entire software inventory
    to a third-party cloud provider (see modules.ai_bridge.providers.experimental.provider_manager)
    every time. Intentionally crude (SequenceMatcher over raw + transliterated
    text, no real phonetics) — the actual "is this really what they meant"
    judgment call is left entirely to the AI resolution step that follows;
    this step only needs to not accidentally drop the right answer."""
    apps = list(apps)
    if len(apps) <= limit:
        return apps

    normalized_query = query.strip().lower()
    scored = [(_similarity(normalized_query, app), app) for app in apps]
    scored.sort(key=lambda pair: pair[0], reverse=True)
    if scored[0][0] < _MIN_USEFUL_SCORE:
        return apps[:limit]
    return [app for _, app in scored[:limit]]
