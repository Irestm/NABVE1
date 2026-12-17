from __future__ import annotations

import re

from core.voice.intent.rules import Command, Rule, Utterance, match_pattern

_INSTALLER_BUTTON_KINDS: dict[str, str] = {
    "далее": "next",
    "дальше": "next",
    "продолжить": "next",
    "next": "next",
    "continue": "next",
    "далі": "next",
    "установить": "install",
    "установи": "install",
    "инсталлировать": "install",
    "install": "install",
    "встановити": "install",
    "готово": "finish",
    "завершить": "finish",
    "finish": "finish",
    "done": "finish",
    "завершити": "finish",
    "принять": "accept",
    "согласен": "accept",
    "принимаю": "accept",
    "accept": "accept",
    "agree": "accept",
    "прийняти": "accept",
}

_INSTALLER_BUTTON_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^нажми(?:\s+кнопку)?\s+(?P<label>[\w'ії-]+)(?:\s+в\s+установщике)?$"),
    "uk": re.compile(r"^натисни(?:\s+кнопку)?\s+(?P<label>[\w'ії-]+)$"),
    "en": re.compile(r"^(?:click|press)\s+(?:the\s+)?(?P<label>[\w-]+)(?:\s+button)?$"),
}

_SOFTWARE_INSTALL_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        r"^(?:установи|установить|поставь|инсталлируй|доустанови)\s+(?:мне\s+|нам\s+|себе\s+)?(?P<marker>программу\s+|приложение\s+|прогу\s+)?(?P<app>.+)$"
    ),
    "uk": re.compile(
        r"^(?:встанови|встановити|інсталюй)\s+(?:мені\s+|нам\s+|собі\s+)?(?P<marker>програму\s+|застосунок\s+|додаток\s+)?(?P<app>.+)$"
    ),
    "en": re.compile(r"^install\s+(?:me\s+)?(?P<marker>the\s+app\s+|app\s+|program\s+|software\s+)?(?P<app>.+)$"),
}


def _click_installer_button(utterance: Utterance) -> Command | None:
    """Only a known wizard button: any other label is left to the general
    "нажми ..." rule."""
    match = match_pattern(utterance, _INSTALLER_BUTTON_PATTERNS)
    if match is None:
        return None
    button = _INSTALLER_BUTTON_KINDS.get(match.group("label"))
    return Command(name="installer_click_button", params={"button": button}) if button is not None else None


def _install(utterance: Utterance) -> Command | None:
    """Verbs like "поставь" are ambiguous, so without an explicit "программу"
    the name has to be a package this assistant knows."""
    from modules.software_installer import package_map

    match = match_pattern(utterance, _SOFTWARE_INSTALL_PATTERNS)
    if match is None:
        return None
    app = match.group("app").strip()
    if not app or not (match.group("marker") or package_map.resolve(app) is not None):
        return None
    return Command(name="software_install", params={"app": app})


RULES: tuple[Rule, ...] = (_click_installer_button, _install)
