from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

import pytest

from core.voice.flows import utterance
from core.voice.flows.turn import VoiceTurn
from core.voice.intent import Command
from modules.custom_commands.domain import ActionType, CustomCommand

INSTRUCTION = CustomCommand(
    "txt", "погода", ActionType.TEXT_INSTRUCTION, {"instruction": "какая погода и какие новости"}
)
APP = CustomCommand("app", "игра", ActionType.LAUNCH_APP, {"executable_path": "/opt/game"})


class FakeTurn:
    spoken_language: str = "ru"
    response_language: str = "ru"

    def __init__(self, answer: bool | None) -> None:
        self.answer: bool | None = answer
        self.asked: list[str] = []
        self.said: list[str] = []
        self.dialog: SimpleNamespace = SimpleNamespace(last_exchange=None)

    def text(self, message: Any, **values: Any) -> str:
        return message.ru.format(**values) if values else message.ru

    def ask_yes_no(self, question: str, _language: str) -> bool | None:
        self.asked.append(question)
        return self.answer

    def say(self, text: str) -> bool:
        self.said.append(text)
        return False


@pytest.fixture
def executed(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    names: list[str] = []

    def execute(command: Command, _turn: VoiceTurn) -> bool:
        names.append(command.name)
        return False

    monkeypatch.setattr(utterance, "_execute", execute)
    monkeypatch.setattr(utterance.confirmation_phrase, "is_enabled", lambda: False)
    monkeypatch.setattr(utterance.custom_commands, "requires_confirmation", lambda: True)
    return names


@pytest.mark.parametrize(
    "answer, interrupted, names, replies",
    [(None, True, [], 0), (False, False, [], 1), (True, False, ["custom_app"], 0)],
)
def test_app_waits_for_the_spoken_answer(
    monkeypatch: pytest.MonkeyPatch,
    executed: list[str],
    answer: bool | None,
    interrupted: bool,
    names: list[str],
    replies: int,
) -> None:
    monkeypatch.setattr(utterance.custom_commands, "match", lambda _text: APP)
    turn = FakeTurn(answer)
    assert utterance.run("игра", cast(VoiceTurn, turn)) is interrupted
    assert (len(turn.asked), executed, len(turn.said)) == (1, names, replies)


def test_instruction_with_its_own_phrase_is_asked_about_and_run_once(
    monkeypatch: pytest.MonkeyPatch, executed: list[str]
) -> None:
    seen: list[str] = []

    def interpret(text: str, _turn: VoiceTurn) -> tuple[Command, bool]:
        seen.append(text)
        return Command(name="weather", params={}), False

    monkeypatch.setattr(utterance.custom_commands, "match", lambda text: INSTRUCTION if "погода" in text else None)
    monkeypatch.setattr(utterance, "_interpret", interpret)
    turn = FakeTurn(True)
    assert utterance.run("погода", cast(VoiceTurn, turn)) is False
    assert (len(turn.asked), seen, executed) == (1, ["какая погода и какие новости"], ["weather"])
