from __future__ import annotations

import asyncio

from core.dispatcher import CommandDispatcher
from core.voice.flows import screen_actions
from core.voice.flows import turn as turn_module
from core.voice.intent import Command
from core.voice.pipeline import VoiceAssistantLoop
from core.voice.stt import TranscriptionResult
from modules.ui_automation.domain import UIStep


def _make_loop(dispatcher: CommandDispatcher | None = None) -> VoiceAssistantLoop:
    return VoiceAssistantLoop(dispatcher or CommandDispatcher())


class _FakeSTT:
    def __init__(self, texts: list[str]) -> None:
        self._texts = iter(texts)

    def transcribe(self, audio, language=None) -> TranscriptionResult:
        return TranscriptionResult(text=next(self._texts), detected_language="ru", language_probability=0.99)


def _run_coro_directly(coro, barge_in, language):
    return asyncio.run(coro)


def _patch_no_barge_in(monkeypatch) -> None:
    monkeypatch.setattr(turn_module, "run_cancellable", _run_coro_directly)


_STEPS = [UIStep(action="press_key", key="Escape")]


def test_resolve_ui_action_dispatches_and_confirms_after_announcing(monkeypatch) -> None:
    _patch_no_barge_in(monkeypatch)

    async def fake_ground(raw_text: str):
        assert raw_text == "нажми эскейп"
        return _STEPS

    monkeypatch.setattr(screen_actions.ui_service_layer, "ground_instruction", fake_ground)
    monkeypatch.setattr(screen_actions.ui_announce, "describe_steps", lambda steps, lang: "Нажимаю Escape.")

    executed: list[dict] = []

    async def handler(params: dict) -> dict:
        executed.append(params)
        return {"message": "Готово."}

    dispatcher = CommandDispatcher()
    dispatcher.register("ui_action", handler, dangerous=True, description="")
    loop = _make_loop(dispatcher)

    spoken: list[str] = []
    monkeypatch.setattr(loop, "_speak_safely", lambda tts, text, language: spoken.append(text) or False)

    command = Command(name="ui_action", params={"raw_text": "нажми эскейп"})

    result, interrupted = screen_actions.perform_ui_action(command, loop._build_turn(None, None, "ru", "ru"))

    assert result is None
    assert interrupted is False
    assert spoken == ["Нажимаю Escape.", "Готово."]
    assert executed == [{"steps": [{"action": "press_key", "key": "Escape"}], "announcement": "Нажимаю Escape."}]


def test_resolve_ui_action_does_not_dispatch_when_announcement_is_interrupted(monkeypatch) -> None:
    _patch_no_barge_in(monkeypatch)

    async def fake_ground(raw_text: str):
        return _STEPS

    monkeypatch.setattr(screen_actions.ui_service_layer, "ground_instruction", fake_ground)
    monkeypatch.setattr(screen_actions.ui_announce, "describe_steps", lambda steps, lang: "Нажимаю Escape.")

    executed: list[dict] = []

    async def handler(params: dict) -> dict:
        executed.append(params)
        return {"message": "Готово."}

    dispatcher = CommandDispatcher()
    dispatcher.register("ui_action", handler, dangerous=True, description="")
    loop = _make_loop(dispatcher)

    monkeypatch.setattr(loop, "_speak_safely", lambda tts, text, language: True)

    command = Command(name="ui_action", params={"raw_text": "нажми эскейп"})

    result, interrupted = screen_actions.perform_ui_action(command, loop._build_turn(None, None, "ru", "ru"))

    assert result is None
    assert interrupted is True
    assert executed == []


def test_resolve_ui_action_gives_up_when_grounding_finds_nothing(monkeypatch) -> None:
    _patch_no_barge_in(monkeypatch)

    async def fake_ground(raw_text: str):
        return None

    monkeypatch.setattr(screen_actions.ui_service_layer, "ground_instruction", fake_ground)

    dispatcher = CommandDispatcher()
    loop = _make_loop(dispatcher)
    monkeypatch.setattr(loop, "_speak_safely", lambda tts, text, language: False)

    command = Command(name="ui_action", params={"raw_text": "что-то невнятное"})

    result, interrupted = screen_actions.perform_ui_action(command, loop._build_turn(None, None, "ru", "ru"))

    assert result is None
    assert interrupted is False


def test_resolve_ui_action_dispatches_directly_when_not_registered_dangerous(monkeypatch) -> None:
    _patch_no_barge_in(monkeypatch)

    async def fake_ground(raw_text: str):
        return _STEPS

    monkeypatch.setattr(screen_actions.ui_service_layer, "ground_instruction", fake_ground)
    monkeypatch.setattr(screen_actions.ui_announce, "describe_steps", lambda steps, lang: "Нажимаю Escape.")

    executed: list[dict] = []

    async def handler(params: dict) -> dict:
        executed.append(params)
        return {"message": "Готово."}

    dispatcher = CommandDispatcher()
    dispatcher.register("ui_action", handler, dangerous=False, description="")
    loop = _make_loop(dispatcher)
    monkeypatch.setattr(loop, "_speak_safely", lambda tts, text, language: False)

    command = Command(name="ui_action", params={"raw_text": "нажми эскейп"})

    result, interrupted = screen_actions.perform_ui_action(command, loop._build_turn(None, None, "ru", "ru"))

    assert result is None
    assert interrupted is False
    assert len(executed) == 1
