from __future__ import annotations

import threading
from dataclasses import replace
from datetime import datetime
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

import core.voice.pipeline as pipeline_module
from core.dispatcher import CommandDispatcher
from core.voice.flows import free_text, launching, scheduling
from core.voice.intent import Command
from core.voice.pipeline import VoiceAssistantLoop
from core.voice.responses import not_understood
from core.voice.transcription import TranscriptionResult


class _IdleBargeIn:
    def run(self, language: str, stop_event: threading.Event, interrupted: threading.Event, **kwargs: Any) -> None:
        stop_event.wait(5.0)


class _ScriptedStt:
    def __init__(self, *texts: str) -> None:
        self._texts = list(texts)
        self.calls = 0

    def transcribe(self, audio: Any, language: str | None = None) -> TranscriptionResult:
        self.calls += 1
        return TranscriptionResult(text=self._texts.pop(0), detected_language="ru", language_probability=0.9)


class _Speech:
    def __init__(self, interrupt_on: str | None = None) -> None:
        self.interrupt_on = interrupt_on
        self.said: list[str] = []

    def __call__(self, tts: Any, text: str, language: str) -> bool:
        self.said.append(text)
        return self.interrupt_on is not None and self.interrupt_on in text


def _loop(monkeypatch: pytest.MonkeyPatch, speech: _Speech, **settings: Any) -> VoiceAssistantLoop:
    loop = VoiceAssistantLoop(CommandDispatcher(), replace(pipeline_module.voice_settings, **settings))
    loop._barge_in = _IdleBargeIn()  # type: ignore[assignment]
    monkeypatch.setattr(loop, "_speak_safely", speech)
    return loop


@pytest.fixture
def recordings(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    calls: list[str] = []

    def until_silence(settings: Any, stop_event: threading.Event, **kwargs: Any) -> np.ndarray:
        calls.append("until_silence")
        return np.ones(4, dtype=np.float32)

    def confirmation(settings: Any, stop_event: threading.Event) -> np.ndarray:
        calls.append("confirmation")
        return np.ones(4, dtype=np.float32)

    monkeypatch.setattr(pipeline_module.audio_io, "record_until_silence", until_silence)
    monkeypatch.setattr(pipeline_module.audio_io, "record_confirmation", confirmation)
    return calls


def _resolved(confident: bool) -> SimpleNamespace:
    return SimpleNamespace(
        is_confident=confident, app=SimpleNamespace(launch_target="steam://run/588650", display_name="Dead Cells")
    )


def _patch_resolver(monkeypatch: pytest.MonkeyPatch, outcome: Any) -> None:
    async def resolve(query: str) -> Any:
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(launching.app_resolver, "resolve", resolve)


_OPEN_APP = Command(name="open_app", params={"target": "дед селс"})


def test_open_app_resolution_failure_keeps_raw_target(monkeypatch: pytest.MonkeyPatch) -> None:
    speech = _Speech()
    _patch_resolver(monkeypatch, RuntimeError("catalog broken"))

    result = launching.open_app(_OPEN_APP, _loop(monkeypatch, speech)._build_turn(None, None, "ru", "ru"))  # type: ignore[arg-type]

    assert result == (_OPEN_APP, False)
    assert speech.said == []


def test_open_app_without_candidates_keeps_raw_target(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_resolver(monkeypatch, None)

    result = launching.open_app(_OPEN_APP, _loop(monkeypatch, _Speech())._build_turn(None, None, "ru", "ru"))  # type: ignore[arg-type]

    assert result == (_OPEN_APP, False)


def test_open_app_confident_match_replaces_target_silently(monkeypatch: pytest.MonkeyPatch) -> None:
    speech = _Speech()
    _patch_resolver(monkeypatch, _resolved(True))

    command, interrupted = launching.open_app(_OPEN_APP, _loop(monkeypatch, speech)._build_turn(None, None, "ru", "ru"))  # type: ignore[arg-type]

    assert interrupted is False
    assert command is not None and command.params["target"] == "steam://run/588650"
    assert speech.said == []


def test_open_app_unsure_match_is_used_after_spoken_yes(monkeypatch: pytest.MonkeyPatch, recordings: list[str]) -> None:
    speech = _Speech()
    _patch_resolver(monkeypatch, _resolved(False))
    stt = _ScriptedStt("да")

    command, interrupted = launching.open_app(_OPEN_APP, _loop(monkeypatch, speech)._build_turn(stt, None, "ru", "ru"))  # type: ignore[arg-type]

    assert interrupted is False
    assert command is not None and command.params["target"] == "steam://run/588650"
    assert speech.said == ["Вы имели в виду Dead Cells?"]
    assert recordings == ["confirmation"]


def test_open_app_unsure_match_is_dropped_after_spoken_no(
    monkeypatch: pytest.MonkeyPatch, recordings: list[str]
) -> None:
    _patch_resolver(monkeypatch, _resolved(False))

    result = launching.open_app(
        _OPEN_APP, _loop(monkeypatch, _Speech())._build_turn(_ScriptedStt("нет"), None, "ru", "ru")
    )

    assert result == (_OPEN_APP, False)


def test_open_app_interrupted_question_aborts(monkeypatch: pytest.MonkeyPatch, recordings: list[str]) -> None:
    _patch_resolver(monkeypatch, _resolved(False))

    result = launching.open_app(
        _OPEN_APP, _loop(monkeypatch, _Speech(interrupt_on="имели"))._build_turn(_ScriptedStt(), None, "ru", "ru")
    )

    assert result == (None, True)
    assert recordings == []


_BARE_MEDIA = Command(name="open_media", params={"kind": "music", "query": ""})


def test_media_mood_question_interrupted_aborts(monkeypatch: pytest.MonkeyPatch, recordings: list[str]) -> None:
    result = launching.open_media(
        _BARE_MEDIA,
        _loop(monkeypatch, _Speech(interrupt_on="настроение"))._build_turn(_ScriptedStt(), None, "ru", "ru"),
    )

    assert result == (None, True)
    assert recordings == []


def test_media_silent_mood_answer_gives_up_quietly(monkeypatch: pytest.MonkeyPatch, recordings: list[str]) -> None:
    speech = _Speech()

    result = launching.open_media(
        _BARE_MEDIA, _loop(monkeypatch, speech)._build_turn(_ScriptedStt("  "), None, "ru", "ru")
    )  # type: ignore[arg-type]

    assert result == (None, False)
    assert speech.said == ["Какое у вас сегодня настроение?"]


@pytest.mark.parametrize("outcome", ["error", "empty"])
def test_media_recommendation_failure_says_not_understood(
    monkeypatch: pytest.MonkeyPatch, recordings: list[str], outcome: str
) -> None:
    speech = _Speech()

    async def recommend(kind: str, mood: str) -> str | None:
        if outcome == "error":
            raise RuntimeError("all adapters failed")
        return ""

    monkeypatch.setattr(launching.recommender, "recommend", recommend)

    result = launching.open_media(
        _BARE_MEDIA, _loop(monkeypatch, speech)._build_turn(_ScriptedStt("весёлое"), None, "ru", "ru")
    )  # type: ignore[arg-type]

    assert result == (None, False)
    assert speech.said[-1] == not_understood("ru")


def _patch_extraction(monkeypatch: pytest.MonkeyPatch, outcome: Any, seen: list[str]) -> None:
    async def extract(text: str) -> Any:
        seen.append(text)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(scheduling.extraction, "extract_event", extract)


def _event() -> SimpleNamespace:
    return SimpleNamespace(
        title="Стоматолог",
        event_time=datetime(2026, 12, 1, 9, 30),
        remind_before_minutes=60,
        recurrence=SimpleNamespace(value="weekly"),
        category="health",
        critical=False,
    )


def test_schedule_event_with_details_becomes_calendar_create_event(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []
    _patch_extraction(monkeypatch, _event(), seen)
    command = Command(name="schedule_event", params={"raw_text": " стоматолог в понедельник "})

    result, interrupted = scheduling.schedule_event(
        command, _loop(monkeypatch, _Speech())._build_turn(None, None, "ru", "ru")
    )  # type: ignore[arg-type]

    assert interrupted is False
    assert seen == ["стоматолог в понедельник"]
    assert result == Command(
        name="calendar_create_event",
        params={
            "title": "Стоматолог",
            "event_time": "2026-12-01T09:30:00",
            "remind_before_minutes": "60",
            "recurrence": "weekly",
            "category": "health",
            "critical": False,
        },
    )


def test_schedule_event_without_details_asks_and_uses_the_answer(
    monkeypatch: pytest.MonkeyPatch, recordings: list[str]
) -> None:
    seen: list[str] = []
    speech = _Speech()
    _patch_extraction(monkeypatch, _event(), seen)

    result, interrupted = scheduling.schedule_event(
        Command(name="schedule_event", params={}),
        _loop(monkeypatch, speech)._build_turn(_ScriptedStt(" стоматолог завтра "), None, "ru", "ru"),
    )

    assert interrupted is False
    assert result is not None and result.name == "calendar_create_event"
    assert speech.said == ["Что и на какое время записать?"]
    assert seen == ["стоматолог завтра"]


def test_schedule_event_question_interrupted_aborts(monkeypatch: pytest.MonkeyPatch, recordings: list[str]) -> None:
    seen: list[str] = []
    _patch_extraction(monkeypatch, _event(), seen)

    result = scheduling.schedule_event(
        Command(name="schedule_event", params={"raw_text": ""}),
        _loop(monkeypatch, _Speech(interrupt_on="записать"))._build_turn(_ScriptedStt(), None, "ru", "ru"),
    )

    assert result == (None, True)
    assert seen == []
    assert recordings == []


def test_schedule_event_silent_answer_gives_up(monkeypatch: pytest.MonkeyPatch, recordings: list[str]) -> None:
    seen: list[str] = []
    _patch_extraction(monkeypatch, _event(), seen)

    result = scheduling.schedule_event(
        Command(name="schedule_event", params={}),
        _loop(monkeypatch, _Speech())._build_turn(_ScriptedStt(""), None, "ru", "ru"),
    )

    assert result == (None, False)
    assert seen == []


@pytest.mark.parametrize("outcome", [None, RuntimeError("AI unavailable")])
def test_schedule_event_extraction_failure_says_not_understood(monkeypatch: pytest.MonkeyPatch, outcome: Any) -> None:
    seen: list[str] = []
    speech = _Speech()
    _patch_extraction(monkeypatch, outcome, seen)

    result = scheduling.schedule_event(
        Command(name="schedule_event", params={"raw_text": "что-то"}),
        _loop(monkeypatch, speech)._build_turn(None, None, "ru", "ru"),
    )

    assert result == (None, False)
    assert speech.said == [not_understood("ru")]


def _patch_free_text(monkeypatch: pytest.MonkeyPatch, outcome: Any, chunks: tuple[str, ...] = ()) -> None:
    async def resolve(text: str, commands: Any, **kwargs: Any) -> tuple[Command | None, str | None]:
        if isinstance(outcome, Exception):
            raise outcome
        for chunk in chunks:
            await kwargs["on_stream_chunk"](chunk)
        return outcome

    monkeypatch.setattr(free_text.ai_router, "resolve_free_text", resolve)


def test_ai_classification_error_says_not_understood(monkeypatch: pytest.MonkeyPatch) -> None:
    speech = _Speech()
    _patch_free_text(monkeypatch, RuntimeError("all adapters down"))

    result = free_text.ask("вопрос", _loop(monkeypatch, speech)._build_turn(None, None, "ru", "ru"))  # type: ignore[arg-type]

    assert result == (None, False)
    assert speech.said == [not_understood("ru")]


def test_ai_answer_is_spoken_remembered_and_opens_follow_up(monkeypatch: pytest.MonkeyPatch) -> None:
    speech = _Speech()
    _patch_free_text(monkeypatch, (None, "Париж."))
    recorded: list[str] = []
    monkeypatch.setattr(free_text, "record_assistant", lambda text, source: recorded.append(text))
    loop = _loop(monkeypatch, speech)
    monkeypatch.setattr(free_text, "continue_dialog", lambda turn: (None, False))

    assert free_text.ask("столица франции", loop._build_turn(None, None, "ru", "ru")) == (None, False)  # type: ignore[arg-type]
    assert speech.said == ["Париж."]
    assert recorded == ["Париж."]
    assert loop._dialog.last_exchange == "Пользователь спросил: «столица франции». Ассистент ответил: «Париж.»."


def test_streamed_ai_answer_is_not_spoken_twice(monkeypatch: pytest.MonkeyPatch) -> None:
    speech = _Speech()
    _patch_free_text(monkeypatch, (None, "Первое. Второе."), chunks=("Первое. ", "Второе."))
    streamed: list[str] = []

    class _FakeTts:
        def synthesize(self, text: str, language: str) -> tuple[np.ndarray, int]:
            streamed.append(text)
            return np.ones(2, dtype=np.float32), 16000

    monkeypatch.setattr(pipeline_module.audio_io, "play_audio", lambda samples, rate, stop_event=None: None)
    loop = _loop(monkeypatch, speech)
    follow_ups: list[str] = []
    monkeypatch.setattr(free_text, "continue_dialog", lambda *a: follow_ups.append("x") or (None, False))

    assert free_text.ask("расскажи", loop._build_turn(None, _FakeTts(), "ru", "ru")) == (None, False)  # type: ignore[arg-type]
    assert streamed == ["Первое.", "Второе."]
    assert speech.said == []
    assert follow_ups == ["x"]
