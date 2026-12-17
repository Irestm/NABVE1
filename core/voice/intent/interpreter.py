from __future__ import annotations

from core.voice.intent import (
    apps,
    creation,
    interface,
    levels,
    messaging,
    modes,
    planner,
    playback,
    power,
    software,
    weather,
)
from core.voice.intent.rules import Command, Rule, Utterance, normalize

RULES: tuple[Rule, ...] = (
    *power.RULES,
    *software.RULES,
    *interface.RULES,
    *weather.RULES,
    *levels.RULES,
    *modes.RULES,
    *playback.RULES,
    creation.generate_image,
    planner.schedule_event,
    playback.open_media,
    apps.close_app,
    apps.act_on_screen,
    *messaging.RULES,
    *creation.EDITOR_RULES,
    apps.open_app,
)
"""The first rule that matches wins, so the order is part of the meaning:
specific phrases go before the general "нажми ..." and "открой ..." ones,
which would otherwise swallow them."""


def interpret(text: str, language: str) -> Command | None:
    """Recognises a command by fixed rules, without any model. None means
    the text should go on to plugins and the AI."""
    normalized = normalize(text)
    if not normalized:
        return None
    utterance = Utterance(text=text, normalized=normalized, language=language)
    for rule in RULES:
        command = rule(utterance)
        if command is not None:
            return command
    return None
