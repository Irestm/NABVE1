from __future__ import annotations

import pytest

from core.voice.intent import Command
from modules.delayed_execution import resolver


def test_resolves_a_rule_based_command() -> None:
    command = resolver.resolve_command("заблокируй экран", "ru")
    assert command is not None and command.name == "lock_screen"


def test_returns_none_when_the_whole_local_chain_declines(monkeypatch) -> None:
    monkeypatch.setattr(resolver, "interpret", lambda text, language: None)
    monkeypatch.setattr(resolver, "match_plugin_command", lambda text: None)
    monkeypatch.setattr(resolver.command_classifier, "match_system_command", lambda text: None)
    assert resolver.resolve_command("что-то невнятное", "ru") is None


def test_resolve_command_returns_the_raw_command_for_plan_to_judge(monkeypatch) -> None:
    from core.voice.intent import Command

    monkeypatch.setattr(resolver, "interpret", lambda text, language: Command(name="start_board_game", params={}))
    command = resolver.resolve_command("сыграем партию", "ru")
    assert command is not None and command.name == "start_board_game"


@pytest.mark.parametrize("guessed", [True, False])
def test_a_loose_match_is_not_postponed(monkeypatch: pytest.MonkeyPatch, guessed: bool) -> None:
    matched = Command(name="change_volume", params={"delta_percent": "10"}, guessed=guessed)
    monkeypatch.setattr(resolver.command_classifier, "match_system_command", lambda text: matched)

    assert resolver.resolve_command("расскажи коротко", "ru") == (None if guessed else matched)
