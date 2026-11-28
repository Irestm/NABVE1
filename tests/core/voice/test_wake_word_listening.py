from __future__ import annotations

import sys
import threading
from dataclasses import replace
from types import ModuleType
from typing import Any, Iterator

import numpy as np
import pytest

import core.voice.wake_word as wake_word_module
from core.voice.config import VoiceSettings
from core.voice.transcription import TranscriptionResult

_SAMPLE_RATE = 16000


def _silence(seconds: float = 2.0) -> np.ndarray:
    return np.zeros(int(_SAMPLE_RATE * seconds), dtype=np.float32)


def _voiced(seconds: float = 2.0) -> np.ndarray:
    samples = int(_SAMPLE_RATE * seconds)
    time_axis = np.arange(samples, dtype=np.float32) / _SAMPLE_RATE
    harmonics = sum(np.sin(2 * np.pi * 140.0 * k * time_axis) / k for k in range(1, 12))
    noise = np.random.default_rng(1).standard_normal(samples) * 0.05
    return (0.25 * harmonics + noise).astype(np.float32)


class _FakeBuffer:
    windows: list[np.ndarray] = []
    instances: list[_FakeBuffer] = []
    start_error: Exception | None = None

    def __init__(self, settings: VoiceSettings, window_seconds: float = 2.0) -> None:
        self.window_seconds = window_seconds
        self.started = False
        self.stopped = False
        self.reads = 0
        self._windows: Iterator[np.ndarray] = iter(list(_FakeBuffer.windows))
        _FakeBuffer.instances.append(self)

    def start(self) -> None:
        if _FakeBuffer.start_error is not None:
            raise _FakeBuffer.start_error
        self.started = True

    def stop(self) -> None:
        self.stopped = True

    def read_window(self, timeout: float) -> np.ndarray:
        self.reads += 1
        try:
            return next(self._windows)
        except StopIteration:
            raise AssertionError("listener read past the scripted windows") from None


class _ScriptedSTT:
    def __init__(self, replies: list[str | Exception]) -> None:
        self._replies = iter(replies)
        self.calls: list[tuple[int, str | None]] = []

    def transcribe(self, audio: np.ndarray, language: str | None = None) -> TranscriptionResult:
        self.calls.append((audio.size, language))
        reply = next(self._replies)
        if isinstance(reply, Exception):
            raise reply
        return TranscriptionResult(text=reply, detected_language=language, language_probability=0.9)


class _StopAfterReads(threading.Event):
    def __init__(self, buffer_reads: int) -> None:
        super().__init__()
        self._limit = buffer_reads

    def is_set(self) -> bool:
        instances = _FakeBuffer.instances
        return bool(instances) and instances[-1].reads >= self._limit


@pytest.fixture(autouse=True)
def _fake_audio(monkeypatch: pytest.MonkeyPatch) -> None:
    _FakeBuffer.windows = []
    _FakeBuffer.instances = []
    _FakeBuffer.start_error = None
    monkeypatch.setattr(wake_word_module, "RollingAudioBuffer", _FakeBuffer)
    wake_word_module._phrase_stt_by_size.clear()


def _settings(**overrides: Any) -> VoiceSettings:
    return replace(VoiceSettings(), sample_rate=_SAMPLE_RATE, vad_aggressiveness=2, **overrides)


def test_silence_never_reaches_stt_and_listener_stops_on_event() -> None:
    _FakeBuffer.windows = [_silence(), _silence(), _silence()]
    stt = _ScriptedSTT([])

    result = wake_word_module._listen_for_any(
        stt, _settings(wake_gate_min_voiced_ratio=0.05), {"wake": "привет"}, _StopAfterReads(3)  # type: ignore[arg-type]
    )

    assert result is None
    assert stt.calls == []
    buffer = _FakeBuffer.instances[0]
    assert buffer.started and buffer.stopped
    assert buffer.window_seconds == 2.0


def test_voiced_window_passes_the_vad_gate_and_matches_wake_phrase() -> None:
    _FakeBuffer.windows = [_silence(), _voiced()]
    stt = _ScriptedSTT(["Привет, Джарвис!"])
    settings = _settings(wake_gate_min_voiced_ratio=0.05)

    result = wake_word_module._listen_for_any(stt, settings, {"wake": "привет джарвис"}, threading.Event())  # type: ignore[arg-type]

    assert result == "wake"
    assert stt.calls == [(_SAMPLE_RATE * 2, settings.fallback_language)]
    assert _FakeBuffer.instances[0].stopped is True


def test_unrelated_speech_keeps_listening_until_a_phrase_matches() -> None:
    _FakeBuffer.windows = [_voiced(), _voiced(), _voiced()]
    stt = _ScriptedSTT(["какая сегодня погода", "", "стоп"])

    result = wake_word_module._listen_for_any(
        stt, _settings(), {"wake": "привет джарвис", "pause": "стоп"}, threading.Event()  # type: ignore[arg-type]
    )

    assert result == "pause"
    assert len(stt.calls) == 3


def test_disabled_gate_transcribes_even_silence() -> None:
    _FakeBuffer.windows = [_silence()]
    stt = _ScriptedSTT(["привет"])

    result = wake_word_module._listen_for_any(
        stt, _settings(wake_gate_min_voiced_ratio=0.0), {"wake": "привет"}, threading.Event()  # type: ignore[arg-type]
    )

    assert result == "wake"
    assert len(stt.calls) == 1


def test_empty_window_is_skipped_even_with_disabled_gate() -> None:
    _FakeBuffer.windows = [np.zeros(0, dtype=np.float32), _silence()]
    stt = _ScriptedSTT(["привет"])

    result = wake_word_module._listen_for_any(
        stt, _settings(wake_gate_min_voiced_ratio=0.0), {"wake": "привет"}, threading.Event()  # type: ignore[arg-type]
    )

    assert result == "wake"
    assert stt.calls == [(_SAMPLE_RATE * 2, "ru")]


def test_stop_event_set_before_start_never_reads_the_mic() -> None:
    stop_event = threading.Event()
    stop_event.set()

    result = wake_word_module._listen_for_any(_ScriptedSTT([]), _settings(), {"wake": "x"}, stop_event)  # type: ignore[arg-type]

    assert result is None
    buffer = _FakeBuffer.instances[0]
    assert buffer.reads == 0
    assert buffer.stopped is True


def test_stt_error_propagates_and_still_releases_the_mic() -> None:
    _FakeBuffer.windows = [_voiced()]
    stt = _ScriptedSTT([RuntimeError("whisper crashed")])

    with pytest.raises(RuntimeError, match="whisper crashed"):
        wake_word_module._listen_for_any(stt, _settings(), {"wake": "привет"}, threading.Event())  # type: ignore[arg-type]

    assert _FakeBuffer.instances[0].stopped is True


def test_mic_start_failure_propagates_without_transcribing() -> None:
    _FakeBuffer.start_error = RuntimeError("No audio backend available")
    stt = _ScriptedSTT([])

    with pytest.raises(RuntimeError, match="No audio backend"):
        wake_word_module._listen_for_any(stt, _settings(), {"wake": "привет"}, threading.Event())  # type: ignore[arg-type]

    assert stt.calls == []


class _FakeListeningSTT:
    sizes: list[str | None] = []
    replies: list[str] = []

    def __init__(self, settings: VoiceSettings, model_size: str | None = None) -> None:
        _FakeListeningSTT.sizes.append(model_size)
        self._replies = iter(list(_FakeListeningSTT.replies))

    def transcribe(self, audio: np.ndarray, language: str | None = None) -> TranscriptionResult:
        return TranscriptionResult(text=next(self._replies), detected_language=language, language_probability=1.0)


@pytest.fixture
def fake_listening_stt(monkeypatch: pytest.MonkeyPatch) -> type[_FakeListeningSTT]:
    _FakeListeningSTT.sizes = []
    _FakeListeningSTT.replies = []
    monkeypatch.setattr(wake_word_module, "ListeningSpeechToText", _FakeListeningSTT)
    return _FakeListeningSTT


def test_keyword_detector_uses_wake_tier_and_detects_wake_word(fake_listening_stt: type[_FakeListeningSTT]) -> None:
    settings = _settings(wake_word="ассистент", whisper_wake_model_size="tiny")
    fake_listening_stt.replies = ["эй ассистент"]
    _FakeBuffer.windows = [_voiced()]

    detector = wake_word_module.get_wake_word_detector(settings)

    assert isinstance(detector, wake_word_module.KeywordWakeWordDetector)
    assert detector.listen(threading.Event()) is True
    assert fake_listening_stt.sizes == ["tiny"]


def test_keyword_detector_returns_false_when_stopped(fake_listening_stt: type[_FakeListeningSTT]) -> None:
    settings = _settings(wake_word="ассистент")
    fake_listening_stt.replies = ["что-то другое"]
    _FakeBuffer.windows = [_voiced()]

    detector = wake_word_module.KeywordWakeWordDetector(settings)

    assert detector.listen(_StopAfterReads(1)) is False


def test_listen_for_phrases_runs_end_to_end_with_extra_stop_event(fake_listening_stt: type[_FakeListeningSTT]) -> None:
    extra = threading.Event()
    extra.set()

    result = wake_word_module.listen_for_phrases(
        _settings(), {"wake": "привет"}, threading.Event(), extra_stop_event=extra
    )

    assert result is None
    assert _FakeBuffer.instances[0].reads == 0


def test_porcupine_backend_requires_access_key() -> None:
    settings = _settings(wake_word_backend="porcupine", porcupine_access_key=None)

    with pytest.raises(RuntimeError, match="PORCUPINE_ACCESS_KEY"):
        wake_word_module.get_wake_word_detector(settings)


def test_porcupine_missing_package_raises_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "pvporcupine", None)
    detector = wake_word_module.PorcupineWakeWordDetector(
        _settings(wake_word_backend="porcupine", porcupine_access_key="key")
    )

    with pytest.raises(RuntimeError, match="pvporcupine is not installed"):
        detector.listen(threading.Event())


class _FakePorcupine:
    sample_rate = 16000
    frame_length = 512

    def __init__(self, hits: list[int]) -> None:
        self._hits = iter(hits)
        self.deleted = False
        self.processed = 0

    def process(self, pcm: np.ndarray) -> int:
        assert pcm.dtype == np.int16
        self.processed += 1
        return next(self._hits)

    def delete(self) -> None:
        self.deleted = True


class _FakeRawStream:
    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs

    def __enter__(self) -> _FakeRawStream:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def read(self, frames: int) -> tuple[bytes, bool]:
        return np.zeros(frames, dtype=np.int16).tobytes(), False


def _install_porcupine(monkeypatch: pytest.MonkeyPatch, porcupine: _FakePorcupine) -> list[dict[str, Any]]:
    created: list[dict[str, Any]] = []
    module = ModuleType("pvporcupine")

    def create(**kwargs: Any) -> _FakePorcupine:
        created.append(kwargs)
        return porcupine

    module.create = create  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pvporcupine", module)
    sounddevice = ModuleType("sounddevice")
    sounddevice.RawInputStream = _FakeRawStream  # type: ignore[attr-defined]
    monkeypatch.setattr(wake_word_module, "require_sounddevice", lambda: sounddevice)
    return created


def test_porcupine_detects_keyword_and_releases_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    porcupine = _FakePorcupine([-1, -1, 0])
    created = _install_porcupine(monkeypatch, porcupine)
    detector = wake_word_module.get_wake_word_detector(
        _settings(wake_word_backend="porcupine", porcupine_access_key="key", porcupine_keyword_path=None)
    )

    assert detector.listen(threading.Event()) is True
    assert porcupine.processed == 3
    assert porcupine.deleted is True
    assert created == [{"access_key": "key", "keyword_paths": None, "keywords": ["jarvis"]}]


def test_porcupine_uses_custom_keyword_path(monkeypatch: pytest.MonkeyPatch) -> None:
    porcupine = _FakePorcupine([0])
    created = _install_porcupine(monkeypatch, porcupine)
    detector = wake_word_module.PorcupineWakeWordDetector(
        _settings(wake_word_backend="porcupine", porcupine_access_key="key", porcupine_keyword_path="/k.ppn")
    )

    assert detector.listen(threading.Event()) is True
    assert created[0]["keyword_paths"] == ["/k.ppn"]
    assert created[0]["keywords"] is None


def test_porcupine_returns_false_when_stopped_and_releases_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    porcupine = _FakePorcupine([])
    _install_porcupine(monkeypatch, porcupine)
    detector = wake_word_module.PorcupineWakeWordDetector(
        _settings(wake_word_backend="porcupine", porcupine_access_key="key")
    )
    stop_event = threading.Event()
    stop_event.set()

    assert detector.listen(stop_event) is False
    assert porcupine.processed == 0
    assert porcupine.deleted is True


@pytest.mark.xfail(
    reason="BUG: PorcupineWakeWordDetector.listen calls require_sounddevice() before the try/finally, "
    "so porcupine.delete() is skipped and the native Porcupine handle leaks when PortAudio is unavailable",
    strict=True,
)
def test_porcupine_releases_engine_when_audio_backend_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    porcupine = _FakePorcupine([])
    _install_porcupine(monkeypatch, porcupine)

    def no_audio() -> ModuleType:
        raise RuntimeError("No audio backend available")

    monkeypatch.setattr(wake_word_module, "require_sounddevice", no_audio)
    detector = wake_word_module.PorcupineWakeWordDetector(
        _settings(wake_word_backend="porcupine", porcupine_access_key="key")
    )

    with pytest.raises(RuntimeError, match="No audio backend"):
        detector.listen(threading.Event())
    assert porcupine.deleted is True
