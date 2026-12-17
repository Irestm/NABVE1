from __future__ import annotations

import dataclasses

import numpy as np

import core.voice.pipeline as pipeline_module
from core.dispatcher import CommandDispatcher
from core.voice.config import voice_settings
from core.voice.flows import free_text
from core.voice.intent import Command
from core.voice.pipeline import VoiceAssistantLoop
from core.voice.stt import TranscriptionResult


def _make_loop(**settings_overrides: object) -> VoiceAssistantLoop:
    settings = dataclasses.replace(voice_settings, **settings_overrides) if settings_overrides else voice_settings
    return VoiceAssistantLoop(CommandDispatcher(), settings)


class _FakeSTT:
    def __init__(self, texts: list[str]) -> None:
        self._texts = iter(texts)

    def transcribe(self, audio, language=None) -> TranscriptionResult:
        return TranscriptionResult(text=next(self._texts), detected_language="ru", language_probability=0.99)


def test_disabled_when_follow_up_window_is_zero(monkeypatch) -> None:
    loop = _make_loop(follow_up_window_seconds=0.0)
    called = []
    monkeypatch.setattr(pipeline_module.audio_io, "record_until_silence", lambda *a, **k: called.append(1))

    result = free_text.continue_dialog(loop._build_turn(_FakeSTT([]), None, "ru", "ru"))

    assert result == (None, False)
    assert called == []


def test_returns_none_false_on_silence(monkeypatch) -> None:
    loop = _make_loop()
    monkeypatch.setattr(pipeline_module.audio_io, "record_until_silence", lambda *a, **k: np.zeros(0, dtype=np.float32))

    result = free_text.continue_dialog(loop._build_turn(_FakeSTT([]), None, "ru", "ru"))

    assert result == (None, False)


def test_listens_with_onset_timeout_from_settings(monkeypatch) -> None:
    loop = _make_loop(follow_up_window_seconds=7.0)
    captured: dict = {}

    def fake_record(settings, stop_event, *, onset_timeout_seconds=None):
        captured["onset_timeout_seconds"] = onset_timeout_seconds
        return np.zeros(0, dtype=np.float32)

    monkeypatch.setattr(pipeline_module.audio_io, "record_until_silence", fake_record)

    free_text.continue_dialog(loop._build_turn(_FakeSTT([]), None, "ru", "ru"))

    assert captured["onset_timeout_seconds"] == 7.0


def test_recurses_into_classify_via_ai_bridge_on_captured_follow_up(monkeypatch) -> None:
    loop = _make_loop()
    monkeypatch.setattr(pipeline_module.audio_io, "record_until_silence", lambda *a, **k: np.ones(10, dtype=np.float32))

    recorded: dict = {}

    def fake_classify(text, turn):
        recorded["text"] = text
        return None, False

    monkeypatch.setattr(free_text, "ask", fake_classify)

    stt = _FakeSTT(["а что насчёт завтра"])
    result = free_text.continue_dialog(loop._build_turn(stt, None, "ru", "ru"))

    assert recorded["text"] == "а что насчёт завтра"
    assert result == (None, False)


def test_stop_word_during_follow_up_pauses_instead_of_recursing(monkeypatch) -> None:
    loop = _make_loop()
    monkeypatch.setattr(pipeline_module.audio_io, "record_until_silence", lambda *a, **k: np.ones(10, dtype=np.float32))
    monkeypatch.setattr(pipeline_module.profile_service_layer, "get_fact", lambda uow, key: "стоп")
    called = []
    monkeypatch.setattr(free_text, "ask", lambda *a, **k: called.append(1))

    stt = _FakeSTT(["стоп"])
    result = free_text.continue_dialog(loop._build_turn(stt, None, "ru", "ru"))

    assert result == (None, False)
    assert called == []
    assert loop._paused_event.is_set()


def test_empty_transcription_does_not_recurse(monkeypatch) -> None:
    loop = _make_loop()
    monkeypatch.setattr(pipeline_module.audio_io, "record_until_silence", lambda *a, **k: np.ones(10, dtype=np.float32))
    called = []
    monkeypatch.setattr(free_text, "ask", lambda *a, **k: called.append(1))

    stt = _FakeSTT(["   "])
    result = free_text.continue_dialog(loop._build_turn(stt, None, "ru", "ru"))

    assert result == (None, False)
    assert called == []


def test_opens_follow_up_after_uninterrupted_direct_answer(monkeypatch) -> None:
    loop = _make_loop()

    async def fake_resolve_free_text(text, commands, *, on_stream_chunk=None, on_progress=None, context_hint=None):
        return None, "Ответ от облака."

    monkeypatch.setattr(free_text.ai_router, "resolve_free_text", fake_resolve_free_text)
    monkeypatch.setattr(loop, "_speak_safely", lambda tts, text, language: False)

    follow_up_calls: list[int] = []
    monkeypatch.setattr(
        free_text,
        "continue_dialog",
        lambda turn: (follow_up_calls.append(1), (None, False))[1],
    )

    result = free_text.ask("вопрос", loop._build_turn(_FakeSTT([]), None, "ru", "ru"))

    assert result == (None, False)
    assert follow_up_calls == [1]


def test_skips_follow_up_when_answer_was_interrupted(monkeypatch) -> None:
    loop = _make_loop()

    async def fake_resolve_free_text(text, commands, *, on_stream_chunk=None, on_progress=None, context_hint=None):
        return None, "Ответ от облака."

    monkeypatch.setattr(free_text.ai_router, "resolve_free_text", fake_resolve_free_text)
    monkeypatch.setattr(loop, "_speak_safely", lambda tts, text, language: True)

    follow_up_calls: list[int] = []
    monkeypatch.setattr(
        free_text,
        "continue_dialog",
        lambda turn: (follow_up_calls.append(1), (None, False))[1],
    )

    result = free_text.ask("вопрос", loop._build_turn(_FakeSTT([]), None, "ru", "ru"))

    assert result == (None, True)
    assert follow_up_calls == []


def test_skips_follow_up_when_resolved_to_a_dispatchable_command(monkeypatch) -> None:
    loop = _make_loop()

    async def fake_resolve_free_text(text, commands, *, on_stream_chunk=None, on_progress=None, context_hint=None):
        return Command(name="open_app", params={"target": "steam"}), None

    monkeypatch.setattr(free_text.ai_router, "resolve_free_text", fake_resolve_free_text)

    follow_up_calls: list[int] = []
    monkeypatch.setattr(
        free_text,
        "continue_dialog",
        lambda turn: (follow_up_calls.append(1), (None, False))[1],
    )

    result = free_text.ask("открой стим", loop._build_turn(_FakeSTT([]), None, "ru", "ru"))

    assert result == (Command(name="open_app", params={"target": "steam"}), False)
    assert follow_up_calls == []


def test_ai_bridge_progress_updates_state_detail_via_on_progress(monkeypatch) -> None:
    from core.models import AssistantState
    from core.state import state_manager

    loop = _make_loop()
    seen_details: list[str] = []

    async def fake_resolve_free_text(text, commands, *, on_stream_chunk=None, on_progress=None, context_hint=None):
        on_progress("ollama")
        seen_details.append(state_manager.detail)
        on_progress("anthropic_api")
        seen_details.append(state_manager.detail)
        return None, "Ответ от облака."

    monkeypatch.setattr(free_text.ai_router, "resolve_free_text", fake_resolve_free_text)
    monkeypatch.setattr(loop, "_speak_safely", lambda tts, text, language: False)
    monkeypatch.setattr(free_text, "continue_dialog", lambda turn: (None, False))

    free_text.ask("вопрос", loop._build_turn(_FakeSTT([]), None, "ru", "ru"))

    assert seen_details == ["Пробую локальную модель", "Пробую Claude"]
    assert state_manager.state == AssistantState.SPEAKING


def test_skips_follow_up_when_nothing_usable_came_back(monkeypatch) -> None:
    loop = _make_loop()

    async def fake_resolve_free_text(text, commands, *, on_stream_chunk=None, on_progress=None, context_hint=None):
        return None, None

    monkeypatch.setattr(free_text.ai_router, "resolve_free_text", fake_resolve_free_text)
    monkeypatch.setattr(loop, "_speak_safely", lambda tts, text, language: False)

    follow_up_calls: list[int] = []
    monkeypatch.setattr(
        free_text,
        "continue_dialog",
        lambda turn: (follow_up_calls.append(1), (None, False))[1],
    )

    result = free_text.ask("бессвязица", loop._build_turn(_FakeSTT([]), None, "ru", "ru"))

    assert result == (None, False)
    assert follow_up_calls == []
