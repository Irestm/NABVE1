from __future__ import annotations

from core.voice.intent.rules import Command, Rule, Utterance, exact_phrase_rule

_SHOW_WINDOW_PHRASES: dict[str, set[str]] = {
    "ru": {"покажи окно", "разверни окно", "открой интерфейс"},
    "uk": {"покажи вікно", "розгорни вікно", "відкрий інтерфейс"},
    "en": {"show window", "show the window", "expand window"},
}

_HIDE_WINDOW_PHRASES: dict[str, set[str]] = {
    "ru": {"скрой окно", "сверни окно", "спрячь окно"},
    "uk": {"сховай вікно", "згорни вікно"},
    "en": {"hide window", "hide the window", "minimize window"},
}

_CAPABILITIES_PHRASES: dict[str, set[str]] = {
    "ru": {
        "что ты умеешь",
        "что ты умеешь делать",
        "что ты можешь",
        "что умеешь",
        "какие у тебя команды",
        "расскажи что ты умеешь",
        "помощь",
    },
    "uk": {"що ти вмієш", "що ти можеш", "які в тебе команди", "допомога"},
    "en": {"what can you do", "what do you know how to do", "help", "list your commands"},
}


def _list_capabilities(utterance: Utterance) -> Command | None:
    if utterance.normalized not in _CAPABILITIES_PHRASES.get(utterance.language, set()):
        return None
    return Command(name="list_capabilities", params={"language": utterance.language})


RULES: tuple[Rule, ...] = (
    exact_phrase_rule("show_window", _SHOW_WINDOW_PHRASES),
    exact_phrase_rule("hide_window", _HIDE_WINDOW_PHRASES),
    _list_capabilities,
)
