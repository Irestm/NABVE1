from __future__ import annotations

import asyncio
import threading
from collections.abc import Coroutine
from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from core.dispatcher import CommandDispatcher
from core.models import AssistantState
from core.state import state_manager
from core.voice.config import voice_settings
from core.voice.flows import board_games, discussion, fitness, messaging, os_agent, utterance
from core.voice.flows import turn as turn_module
from core.voice.flows.registry import COMMAND_FLOWS
from core.voice.flows.turn import DialogMemory, VoiceTurn
from core.voice.intent import Command
from core.voice.interruption import TurnCancelled
from core.voice.responses import not_understood
from core.voice.transcription import TranscriptionResult
from modules.board_games.domain import GameKind
from modules.os_agent import session as os_agent_session
from modules.os_agent.domain import AgentSession
from modules.ui_automation.domain import UIStep


class _Conversation:
    """Scripted user: `answers` are transcribed in order, and the reply
    containing `interrupt_on` is cut off by the stop word."""

    def __init__(self, *answers: str, interrupt_on: str | None = None) -> None:
        self.answers = list(answers)
        self.interrupt_on = interrupt_on
        self.said: list[tuple[str, str]] = []

    @property
    def texts(self) -> list[str]:
        return [text for text, _language in self.said]

    def speak(self, tts: Any, text: str, language: str) -> bool:
        self.said.append((text, language))
        return self.interrupt_on is not None and self.interrupt_on in text

    def transcribe(self, audio: Any, language: str | None = None) -> TranscriptionResult:
        return TranscriptionResult(text=self.answers.pop(0), detected_language="ru", language_probability=0.9)


@pytest.fixture(autouse=True)
def _no_microphone(monkeypatch: pytest.MonkeyPatch) -> None:
    audio = np.ones(4, dtype=np.float32)
    monkeypatch.setattr(turn_module.audio_io, "record_until_silence", lambda *args, **kwargs: audio)
    monkeypatch.setattr(turn_module.audio_io, "record_confirmation", lambda *args: audio)
    monkeypatch.setattr(turn_module, "run_cancellable", lambda coro, barge_in, language: asyncio.run(coro))


@pytest.fixture(autouse=True)
def _agent_mode_off() -> Any:
    yield
    os_agent_session.finish()


def _turn(conversation: _Conversation, dispatcher: CommandDispatcher | None = None, **overrides: Any) -> VoiceTurn:
    base = VoiceTurn(
        dispatcher=dispatcher or CommandDispatcher(),
        settings=voice_settings,
        stop_event=threading.Event(),
        paused_event=threading.Event(),
        end_discussion=threading.Event(),
        barge_in=SimpleNamespace(),  # type: ignore[arg-type]
        dialog=DialogMemory(),
        speak_safely=conversation.speak,
        command_stt=conversation,  # type: ignore[arg-type]
        tts=SimpleNamespace(),  # type: ignore[arg-type]
        response_language="ru",
        spoken_language="ru",
    )
    return replace(base, **overrides)


def _cancel(coro: Coroutine[Any, Any, Any], barge_in: Any, language: str) -> Any:
    coro.close()
    raise TurnCancelled


def test_interrupted_question_is_never_treated_as_an_answer() -> None:
    conversation = _Conversation("да", interrupt_on="Вопрос")
    turn = _turn(conversation)

    assert turn.ask_yes_no("Вопрос?", "ru") is None
    assert turn.ask_free_text("Вопрос?") is None
    assert conversation.answers == ["да"]


def test_run_or_none_hides_failures_but_not_cancellation(monkeypatch: pytest.MonkeyPatch) -> None:
    async def broken() -> int:
        raise ValueError("boom")

    turn = _turn(_Conversation())
    assert turn.run_or_none(broken(), "failed") is None

    monkeypatch.setattr(turn_module, "run_cancellable", _cancel)
    with pytest.raises(TurnCancelled):
        turn.run_or_none(broken(), "failed")


@pytest.mark.parametrize(("answer", "kind"), [("В шашки", GameKind.CHECKERS), ("давай шахматы", GameKind.CHESS)])
def test_start_game_asks_which_one(monkeypatch: pytest.MonkeyPatch, answer: str, kind: GameKind) -> None:
    started: list[GameKind] = []
    monkeypatch.setattr(board_games.ui_session, "start", started.append)
    monkeypatch.setattr(board_games.service_layer, "render_svg", lambda session: "<svg/>")

    result = board_games.start_game(Command(name="start_board_game", params={}), _turn(_Conversation(answer)))

    assert result == (None, False)
    assert started == [kind]


def test_start_game_gives_up_on_an_unknown_game(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(board_games.ui_session, "start", lambda kind: pytest.fail("no game was named"))
    conversation = _Conversation("в домино")

    assert board_games.start_game(Command(name="start_board_game", params={}), _turn(conversation)) == (None, False)
    assert conversation.texts[-1] == not_understood("ru")


def test_start_game_question_can_be_interrupted() -> None:
    conversation = _Conversation(interrupt_on=board_games.announce.which_game_prompt())

    assert board_games.start_game(Command(name="start_board_game", params={}), _turn(conversation)) == (None, True)


def test_os_agent_stop_leaves_the_mode() -> None:
    os_agent_session.start()
    conversation = _Conversation()

    assert os_agent.stop(Command(name="stop_os_agent", params={}), _turn(conversation)) == (None, False)
    assert os_agent_session.is_active() is False
    assert conversation.texts == [os_agent.announce.mode_stopped_text("ru")]


def test_os_agent_task_cancelled_midway_leaves_the_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    os_agent_session.start()
    monkeypatch.setattr(turn_module, "run_cancellable", _cancel)

    with pytest.raises(TurnCancelled):
        os_agent.run_task(Command(name="os_agent_run_task", params={"raw_text": "x"}), _turn(_Conversation()))
    assert os_agent_session.is_active() is False


@pytest.mark.parametrize(
    ("outcome", "expected"),
    [("throttled", os_agent.announce.throttled_text("ru")), ("stuck", os_agent.announce.stuck_text("тупик", "ru"))],
)
def test_os_agent_reports_why_it_stopped(monkeypatch: pytest.MonkeyPatch, outcome: str, expected: str) -> None:
    async def run_task(task: str) -> AgentSession:
        return AgentSession(task=task, outcome=outcome, summary="тупик")

    monkeypatch.setattr(os_agent.runner, "run_task", run_task)
    conversation = _Conversation()

    os_agent.run_task(Command(name="os_agent_run_task", params={"raw_text": "x"}), _turn(conversation))

    assert conversation.texts == [expected]


def test_fitness_failure_says_not_understood(monkeypatch: pytest.MonkeyPatch) -> None:
    async def broken(parsed: Any, language: str) -> str:
        raise RuntimeError("db locked")

    parsed = SimpleNamespace(category="weight", missing_fields=[])
    monkeypatch.setattr(fitness.intent_parser, "parse", lambda text: parsed)
    monkeypatch.setattr(fitness.voice_commands, "apply_intent", broken)
    conversation = _Conversation()

    fitness.handle_utterance(Command(name="fitness_utterance", params={"text": "вес 80"}), _turn(conversation))

    assert conversation.texts == [not_understood("ru")]


def test_discussion_uses_the_spoken_language_not_the_override() -> None:
    conversation = _Conversation(interrupt_on="Слухаю вашу розмову")
    turn = _turn(conversation, response_language="en", spoken_language="uk")

    assert discussion.start(Command(name="start_discussion", params={}), turn) == (None, True)
    assert [language for _text, language in conversation.said] == ["uk"]


def test_reply_is_not_sent_when_the_read_back_is_interrupted(monkeypatch: pytest.MonkeyPatch) -> None:
    async def clean(text: str) -> str:
        return text

    sent: list[dict[str, Any]] = []

    async def send(params: dict[str, Any]) -> dict[str, Any]:
        sent.append(params)
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("messaging_reply", send, dangerous=True, description="")
    message = SimpleNamespace(id=1, sender_label="Ира", received_at=None)
    monkeypatch.setattr(messaging.service_layer, "list_pending", lambda uow: [message])
    monkeypatch.setattr(messaging.text_cleanup, "clean_dictated_text", clean)
    conversation = _Conversation("привет", interrupt_on="Отправить?")

    result = messaging.reply(Command(name="messaging_reply", params={}), _turn(conversation, dispatcher))

    assert result == (None, True)
    assert sent == []


def test_every_flow_command_is_reachable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(utterance, "UTTERANCE_CLAIMS", ())
    for name in COMMAND_FLOWS:
        seen: list[str] = []
        monkeypatch.setattr(utterance, "interpret", lambda text, language, name=name: Command(name=name, params={}))
        monkeypatch.setattr(messaging, "has_pending_messages", lambda: True)
        monkeypatch.setitem(
            COMMAND_FLOWS, name, lambda command, turn, seen=seen: (seen.append(command.name), (None, False))[1]
        )

        assert utterance.run("команда", _turn(_Conversation())) is False
        assert seen == [name]


def _cancel_call(number: int) -> Any:
    calls = iter(range(1, 100))

    def run(coro: Coroutine[Any, Any, Any], barge_in: Any, language: str) -> Any:
        return _cancel(coro, barge_in, language) if next(calls) == number else asyncio.run(coro)

    return run


@pytest.mark.parametrize(
    ("answers", "cancelled_call"),
    [(("да",), 2), (("да",), 3), (("нет", "да"), 2)],
    ids=["dispatching the actions", "confirming the actions", "explaining"],
)
def test_os_agent_mode_ends_when_the_stop_word_cuts_off_a_later_step(
    monkeypatch: pytest.MonkeyPatch, answers: tuple[str, ...], cancelled_call: int
) -> None:
    async def run_task(task: str) -> AgentSession:
        return AgentSession(task=task, outcome="done", pending=[UIStep(action="press_key", key="enter")])

    async def act(params: dict[str, Any]) -> dict[str, Any]:
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("ui_action", act, dangerous=True, description="")
    os_agent_session.start()
    monkeypatch.setattr(os_agent.runner, "run_task", run_task)
    monkeypatch.setattr(turn_module, "run_cancellable", _cancel_call(cancelled_call))

    with pytest.raises(TurnCancelled):
        os_agent.run_task(
            Command(name="os_agent_run_task", params={"raw_text": "x"}), _turn(_Conversation(*answers), dispatcher)
        )
    assert os_agent_session.is_active() is False


def test_stop_word_while_a_board_move_is_being_resolved_pauses_the_turn(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(board_games.ui_session, "current", lambda: SimpleNamespace())
    monkeypatch.setattr(turn_module, "run_cancellable", _cancel)
    state_manager.set_state(AssistantState.PROCESSING)

    assert utterance.run("пешка е4", _turn(_Conversation())) is True
    assert state_manager.state == AssistantState.IDLE
