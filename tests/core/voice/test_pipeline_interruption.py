from __future__ import annotations

import numpy as np

import core.voice.pipeline as pipeline_module
from core.dispatcher import CommandDispatcher
from core.voice.flows import turn as turn_module
from core.voice.flows import utterance
from core.voice.intent import Command
from core.voice.interruption import TurnCancelled
from core.voice.pipeline import VoiceAssistantLoop
from core.voice.stt import TranscriptionResult
from modules.user_profile.domain import STOP_WORD_KEY


class _FakeSTT:
    def __init__(self, texts: list[str]) -> None:
        self._texts = iter(texts)

    def transcribe(self, audio, language=None) -> TranscriptionResult:
        return TranscriptionResult(text=next(self._texts), detected_language="ru", language_probability=0.99)


class _FakeTTS:
    def synthesize(self, text: str, language: str):
        return np.ones(1, dtype=np.float32), 16000


def _fake_run_cancellable_always_cancels(coro, barge_in, language):
    coro.close()
    raise TurnCancelled


def test_stop_phrase_during_dispatch_prevents_command_from_executing(monkeypatch) -> None:
    executed: list[str] = []

    async def handler(_params: dict) -> dict:
        executed.append("ran")
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("noop", handler, dangerous=False, description="")
    loop = VoiceAssistantLoop(dispatcher)

    monkeypatch.setattr(utterance, "interpret", lambda text, language: Command(name="noop", params={}))
    monkeypatch.setattr(
        pipeline_module.audio_io,
        "record_until_silence",
        lambda settings, stop_event, **kwargs: np.ones(1, dtype=np.float32),
    )
    monkeypatch.setattr(loop, "_learn_facts", lambda text, language: None)
    monkeypatch.setattr(turn_module, "run_cancellable", _fake_run_cancellable_always_cancels)

    result = loop._handle_command(_FakeSTT(["сделай что-нибудь"]), _FakeTTS())

    assert executed == []
    assert result is True


def test_stop_phrase_during_open_app_resolution_is_not_swallowed_as_a_resolution_failure(monkeypatch) -> None:
    executed: list[str] = []

    async def handler(params: dict) -> dict:
        executed.append(params.get("target"))
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("open_app", handler, dangerous=False, description="")
    loop = VoiceAssistantLoop(dispatcher)

    monkeypatch.setattr(
        utterance, "interpret", lambda text, language: Command(name="open_app", params={"target": "стим"})
    )
    monkeypatch.setattr(
        pipeline_module.audio_io,
        "record_until_silence",
        lambda settings, stop_event, **kwargs: np.ones(1, dtype=np.float32),
    )
    monkeypatch.setattr(loop, "_learn_facts", lambda text, language: None)
    monkeypatch.setattr(turn_module, "run_cancellable", _fake_run_cancellable_always_cancels)

    result = loop._handle_command(_FakeSTT(["открой стим"]), _FakeTTS())

    assert executed == []
    assert result is True


def test_stop_word_spoken_as_the_command_itself_pauses_instead_of_running_anything(monkeypatch) -> None:
    executed: list[str] = []

    async def handler(_params: dict) -> dict:
        executed.append("ran")
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("noop", handler, dangerous=False, description="")
    loop = VoiceAssistantLoop(dispatcher)

    monkeypatch.setattr(
        pipeline_module.profile_service_layer,
        "get_fact",
        lambda uow, key: "стоп" if key is STOP_WORD_KEY else None,
    )
    monkeypatch.setattr(utterance, "interpret", lambda text, language: Command(name="noop", params={}))
    monkeypatch.setattr(
        pipeline_module.audio_io,
        "record_until_silence",
        lambda settings, stop_event, **kwargs: np.ones(1, dtype=np.float32),
    )

    result = loop._handle_command(_FakeSTT(["стоп"]), _FakeTTS())

    assert executed == []
    assert result is False
    assert loop._paused_event.is_set()


def test_record_command_audio_brackets_recording_with_a_recording_context_barge_in_monitor(monkeypatch) -> None:
    loop = VoiceAssistantLoop(CommandDispatcher())
    monitor_calls: list[tuple[str, str]] = []

    def fake_run(language, stop_event, interrupted, *, context="speaking"):
        monitor_calls.append((language, context))

    monkeypatch.setattr(loop._barge_in, "run", fake_run)
    monkeypatch.setattr(
        pipeline_module.audio_io,
        "record_until_silence",
        lambda settings, stop_event, **kwargs: np.ones(3, dtype=np.float32),
    )

    audio, interrupted = loop._record_command_audio()

    assert audio.size == 3
    assert interrupted is False
    assert monitor_calls == [(loop._settings.fallback_language, "recording")]


def test_record_command_audio_reports_interrupted_when_monitor_hears_the_stop_word(monkeypatch) -> None:
    loop = VoiceAssistantLoop(CommandDispatcher())

    def fake_run(language, stop_event, interrupted, *, context="speaking"):
        interrupted.set()
        stop_event.set()

    monkeypatch.setattr(loop._barge_in, "run", fake_run)
    monkeypatch.setattr(
        pipeline_module.audio_io,
        "record_until_silence",
        lambda settings, stop_event, **kwargs: np.zeros(0, dtype=np.float32),
    )

    audio, interrupted = loop._record_command_audio()

    assert interrupted is True


def test_handle_command_returns_true_immediately_when_recording_itself_is_interrupted(monkeypatch) -> None:
    executed: list[str] = []

    async def handler(_params: dict) -> dict:
        executed.append("ran")
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("noop", handler, dangerous=False, description="")
    loop = VoiceAssistantLoop(dispatcher)

    monkeypatch.setattr(utterance, "interpret", lambda text, language: Command(name="noop", params={}))
    monkeypatch.setattr(loop, "_record_command_audio", lambda: (np.ones(1, dtype=np.float32), True))

    result = loop._handle_command(_FakeSTT(["стоп"]), _FakeTTS())

    assert executed == []
    assert result is True


def test_stop_phrase_during_ai_bridge_classification_is_not_swallowed_as_a_classification_failure(monkeypatch) -> None:
    executed: list[str] = []

    async def handler(_params: dict) -> dict:
        executed.append("ran")
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("noop", handler, dangerous=False, description="")
    loop = VoiceAssistantLoop(dispatcher)

    monkeypatch.setattr(utterance, "interpret", lambda text, language: None)
    monkeypatch.setattr(utterance, "match_plugin_command", lambda text: None)
    monkeypatch.setattr(utterance.command_classifier, "match_system_command", lambda text: None)
    monkeypatch.setattr(
        pipeline_module.audio_io,
        "record_until_silence",
        lambda settings, stop_event, **kwargs: np.ones(1, dtype=np.float32),
    )
    monkeypatch.setattr(loop, "_learn_facts", lambda text, language: None)
    monkeypatch.setattr(turn_module, "run_cancellable", _fake_run_cancellable_always_cancels)

    result = loop._handle_command(_FakeSTT(["какая-то непонятная фраза"]), _FakeTTS())

    assert executed == []
    assert result is True
