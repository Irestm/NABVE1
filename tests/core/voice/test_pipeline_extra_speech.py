from __future__ import annotations

import asyncio
import threading
from typing import Any

import numpy as np
import pytest

import core.voice.pipeline as pipeline_module
from core.dispatcher import CommandDispatcher
from core.models import AssistantState
from core.state import state_manager
from core.voice.flows.free_text import SentenceStreamSpeaker
from core.voice.flows.stop_word import pause_if_stop_word
from core.voice.pipeline import VoiceAssistantLoop


class _FakeBargeIn:
    def __init__(self, interrupt: bool = False) -> None:
        self.interrupt = interrupt
        self.runs: list[tuple[str, dict[str, Any]]] = []

    def run(self, language: str, stop_event: threading.Event, interrupted: threading.Event, **kwargs: Any) -> None:
        self.runs.append((language, kwargs))
        if self.interrupt:
            interrupted.set()
            stop_event.set()
            return
        stop_event.wait(5.0)


class _FakeTts:
    def __init__(self, samples: np.ndarray | None = None, error: Exception | None = None) -> None:
        self.samples = np.ones(8, dtype=np.float32) if samples is None else samples
        self.error = error
        self.spoken: list[tuple[str, str]] = []

    def synthesize(self, text: str, language: str) -> tuple[np.ndarray, int]:
        self.spoken.append((text, language))
        if self.error is not None:
            raise self.error
        return self.samples, 24000


@pytest.fixture
def played(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    sizes: list[int] = []

    def fake_play(samples: np.ndarray, sample_rate: int, stop_event: threading.Event | None = None) -> None:
        sizes.append(samples.size)

    monkeypatch.setattr(pipeline_module.audio_io, "play_audio", fake_play)
    return sizes


def _speaker(tts: _FakeTts, barge_in: _FakeBargeIn, stop: threading.Event | None = None) -> SentenceStreamSpeaker:
    return SentenceStreamSpeaker(tts, "ru", barge_in, stop or threading.Event())  # type: ignore[arg-type]


def test_stream_speaker_waits_for_a_sentence_boundary(played: list[int]) -> None:
    tts = _FakeTts()
    barge_in = _FakeBargeIn()
    speaker = _speaker(tts, barge_in)

    async def run() -> bool:
        await speaker.feed("Сегодня солнечно")
        assert tts.spoken == []
        await speaker.feed(" и тепло. Завтра")
        await speaker.feed(" будет дождь! А потом")
        return await speaker.finish()

    interrupted = asyncio.run(run())

    assert interrupted is False
    assert [text for text, _ in tts.spoken] == ["Сегодня солнечно и тепло.", "Завтра будет дождь!", "А потом"]
    assert len(played) == 3
    assert len(barge_in.runs) == 1


def test_stream_speaker_aborts_on_degenerate_first_sentence(played: list[int]) -> None:
    tts = _FakeTts()
    barge_in = _FakeBargeIn()
    speaker = _speaker(tts, barge_in)

    async def run() -> None:
        await speaker.feed("да да да да да да да да да да. Остальное")

    with pytest.raises(RuntimeError, match="Degenerate"):
        asyncio.run(run())

    assert speaker.aborted is True
    assert asyncio.run(speaker.finish()) is False
    assert tts.spoken == []
    assert barge_in.runs == []


def test_stream_speaker_skips_sentence_when_tts_fails(played: list[int]) -> None:
    tts = _FakeTts(error=RuntimeError("voice missing"))
    speaker = _speaker(tts, _FakeBargeIn())

    async def run() -> bool:
        await speaker.feed("Первое предложение готово. ")
        return await speaker.finish()

    assert asyncio.run(run()) is False
    assert len(tts.spoken) == 1
    assert played == []


def test_stream_speaker_skips_empty_audio(played: list[int]) -> None:
    tts = _FakeTts(samples=np.zeros(0, dtype=np.float32))
    speaker = _speaker(tts, _FakeBargeIn())

    async def run() -> bool:
        await speaker.feed("Первое предложение готово. Второе.")
        return await speaker.finish()

    asyncio.run(run())

    assert len(tts.spoken) == 2
    assert played == []


def test_stream_speaker_survives_playback_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    attempts: list[int] = []

    def broken_play(samples: np.ndarray, sample_rate: int, stop_event: threading.Event | None = None) -> None:
        attempts.append(1)
        raise OSError("device unplugged")

    monkeypatch.setattr(pipeline_module.audio_io, "play_audio", broken_play)
    tts = _FakeTts()
    speaker = _speaker(tts, _FakeBargeIn())

    async def run() -> bool:
        await speaker.feed("Первое предложение готово. Второе предложение тоже. ")
        return await speaker.finish()

    assert asyncio.run(run()) is False
    assert len(attempts) == 2


def test_stream_speaker_stays_silent_when_voice_loop_is_stopping(played: list[int]) -> None:
    stop = threading.Event()
    stop.set()
    tts = _FakeTts()
    barge_in = _FakeBargeIn()
    speaker = _speaker(tts, barge_in, stop)

    async def run() -> bool:
        await speaker.feed("Первое предложение готово. Ещё")
        return await speaker.finish()

    assert asyncio.run(run()) is False
    assert tts.spoken == []
    assert barge_in.runs == []


def test_stream_speaker_stops_speaking_after_barge_in(played: list[int]) -> None:
    tts = _FakeTts()
    barge_in = _FakeBargeIn(interrupt=True)
    speaker = _speaker(tts, barge_in)

    async def run() -> bool:
        await speaker.feed("Первое предложение готово. ")
        if speaker._monitor_thread is not None:
            speaker._monitor_thread.join(timeout=2.0)
        await speaker.feed("Второе предложение. Третье.")
        return await speaker.finish()

    assert asyncio.run(run()) is True
    assert len(tts.spoken) == 1


def _loop(barge_in: _FakeBargeIn) -> VoiceAssistantLoop:
    loop = VoiceAssistantLoop(CommandDispatcher())
    loop._barge_in = barge_in  # type: ignore[assignment]
    return loop


@pytest.fixture
def recorded(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    texts: list[str] = []
    monkeypatch.setattr(pipeline_module, "record_assistant", lambda text, source: texts.append(text))
    return texts


def test_speak_safely_plays_and_records_the_reply(played: list[int], recorded: list[str]) -> None:
    barge_in = _FakeBargeIn()
    tts = _FakeTts()

    assert _loop(barge_in)._speak_safely(tts, "Готово.", "ru") is False  # type: ignore[arg-type]
    assert played == [8]
    assert recorded == ["Готово."]
    assert barge_in.runs == [("ru", {})]


def test_speak_safely_reports_barge_in(played: list[int], recorded: list[str]) -> None:
    assert _loop(_FakeBargeIn(interrupt=True))._speak_safely(_FakeTts(), "Длинный ответ", "ru") is True  # type: ignore[arg-type]


def test_speak_safely_tts_failure_is_not_an_interruption(played: list[int], recorded: list[str]) -> None:
    barge_in = _FakeBargeIn()

    result = _loop(barge_in)._speak_safely(_FakeTts(error=RuntimeError("no model")), "Текст", "ru")  # type: ignore[arg-type]

    assert result is False
    assert played == []
    assert barge_in.runs == []
    assert recorded == ["Текст"]


def test_speak_safely_empty_audio_skips_playback(played: list[int], recorded: list[str]) -> None:
    tts = _FakeTts(samples=np.zeros(0, dtype=np.float32))

    assert _loop(_FakeBargeIn())._speak_safely(tts, "Текст", "ru") is False  # type: ignore[arg-type]
    assert played == []


def test_speak_safely_does_not_record_blank_text(played: list[int], recorded: list[str]) -> None:
    _loop(_FakeBargeIn())._speak_safely(_FakeTts(), "   ", "ru")  # type: ignore[arg-type]

    assert recorded == []


def test_speak_safely_stops_monitor_even_when_playback_raises(
    monkeypatch: pytest.MonkeyPatch, recorded: list[str]
) -> None:
    def broken_play(samples: np.ndarray, sample_rate: int, stop_event: threading.Event | None = None) -> None:
        raise OSError("device busy")

    monkeypatch.setattr(pipeline_module.audio_io, "play_audio", broken_play)
    barge_in = _FakeBargeIn()

    with pytest.raises(OSError):
        _loop(barge_in)._speak_safely(_FakeTts(), "Текст", "ru")  # type: ignore[arg-type]
    assert len(barge_in.runs) == 1


def test_requests_are_refused_while_loop_is_not_running() -> None:
    loop = _loop(_FakeBargeIn())

    assert loop.is_running is False
    assert loop.request_manual_wake() is False
    assert loop.request_pause() is False
    assert loop.request_discussion_mode() is False
    assert loop.request_end_discussion() is False
    assert loop._manual_trigger_event.is_set() is False
    assert loop._paused_event.is_set() is False


def test_running_loop_accepts_wake_pause_and_discussion_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    loop = _loop(_FakeBargeIn())
    release = threading.Event()
    monkeypatch.setattr(loop, "_run", lambda: release.wait(5.0))
    loop.start()
    try:
        assert loop.is_running is True
        loop.start()
        assert loop.request_pause() is True
        assert loop._paused_event.is_set()
        assert state_manager.state == AssistantState.PAUSED
        loop._manual_trigger_event.clear()
        assert loop.request_manual_wake() is True
        assert not loop._paused_event.is_set()
        assert loop._manual_trigger_event.is_set()
        assert loop.request_discussion_mode() is True
        assert loop._pending_discussion is True
    finally:
        release.set()
        loop.stop()
    assert loop.is_running is False
    assert loop._stop_event.is_set()
    assert state_manager.state == AssistantState.IDLE


def test_clear_dialog_context_drops_last_exchange() -> None:
    loop = _loop(_FakeBargeIn())
    loop._dialog.last_exchange = "Пользователь спросил: «x»."

    loop.clear_dialog_context()

    assert loop._dialog.last_exchange is None


def test_ack_language_prefers_response_override() -> None:
    from dataclasses import replace

    base = pipeline_module.voice_settings
    plain = VoiceAssistantLoop(CommandDispatcher(), replace(base, response_language_override=None))
    override = VoiceAssistantLoop(CommandDispatcher(), replace(base, response_language_override="en"))

    assert plain._ack_language() == base.fallback_language
    assert override._ack_language() == "en"


def test_pause_if_stop_word_pauses_on_match(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pipeline_module.profile_service_layer, "get_fact", lambda uow, key: "банан")
    loop = _loop(_FakeBargeIn())

    assert pause_if_stop_word("банан", loop._paused_event, context="test") is True
    assert loop._paused_event.is_set()
    assert state_manager.state == AssistantState.PAUSED


@pytest.mark.parametrize(("stop_word", "text"), [(None, "банан"), ("", "банан"), ("банан", "какая погода")])
def test_pause_if_stop_word_ignores_non_matches(
    monkeypatch: pytest.MonkeyPatch, stop_word: str | None, text: str
) -> None:
    monkeypatch.setattr(pipeline_module.profile_service_layer, "get_fact", lambda uow, key: stop_word)
    loop = _loop(_FakeBargeIn())

    assert pause_if_stop_word(text, loop._paused_event, context="test") is False
    assert not loop._paused_event.is_set()
