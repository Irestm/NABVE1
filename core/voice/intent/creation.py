from __future__ import annotations

import re

from core.voice.intent.rules import Command, Rule, Utterance, contains_any, match_pattern, pattern_rule

_IMAGE_GENERATION_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:сгенерируй|сгенерируем|нарисуй|нарисуем)(?:\s+изображение|\s+картинку)?\s+(.+)$"),
    "uk": re.compile(r"^(?:згенеруй|намалюй)(?:\s+зображення|\s+картинку)?\s+(.+)$"),
    "en": re.compile(r"^(?:generate|draw)\s+(?:an?\s+)?(?:image|picture)\s+(?:of\s+)?(.+)$"),
}

_CODE_ANALYSIS_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:проанализируй код|объясни код|проверь код)$"),
    "uk": re.compile(r"^(?:проаналізуй код|поясни код)$"),
    "en": re.compile(r"^(?:analyze|explain|review)\s+(?:the\s+)?code$"),
}

_FIGMA_TRIGGER_WORDS: dict[str, tuple[str, ...]] = {
    "ru": ("в фигме", "в figma", "фигма", "фигму", "слой", "фрейм", "прямоугольник"),
    "uk": (
        "фігм",
        "figma",
        "фрейм",
        "прямокутник",
        "виділи шар ",
        "вибери шар ",
        "обери шар ",
        "видали шар ",
        "перемісти шар ",
        "посунь шар ",
        "пересунь шар ",
        "розмір шару ",
        "пофарбуй шар ",
        "перефарбуй шар ",
        "зафарбуй шар ",
        "зроби шар ",
        "згрупуй шари",
        "експортуй шар",
    ),
    "en": ("in figma", "figma", "layer", "frame", "rectangle"),
}


def _analyze_code(utterance: Utterance) -> Command | None:
    if match_pattern(utterance, _CODE_ANALYSIS_PATTERNS) is None:
        return None
    return Command(name="analyze_active_editor", params={})


def _control_figma(utterance: Utterance) -> Command | None:
    """Passes the original text on: Figma commands have a parser of their
    own (modules/figma_control/command_parser.py)."""
    if not contains_any(utterance, _FIGMA_TRIGGER_WORDS):
        return None
    return Command(name="figma_command", params={"text": utterance.text})


generate_image: Rule = pattern_rule("generate_image", _IMAGE_GENERATION_PATTERNS, "prompt")

EDITOR_RULES: tuple[Rule, ...] = (_analyze_code, _control_figma)
