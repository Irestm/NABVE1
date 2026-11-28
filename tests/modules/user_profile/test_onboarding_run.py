from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pytest

from core.voice.config import VoiceSettings
from modules.user_profile import onboarding
from modules.user_profile.domain import FactCategory


@dataclass
class _Transcript:
    text: str
    detected_language: str | None
    language_probability: float


@dataclass
class _Recorder:
    spoken: list[tuple[str, str]] = field(default_factory=list)
    facts: list[tuple[str, str, FactCategory, float]] = field(default_factory=list)
    completed: int = 0
    recordings: int = 0
    transcribed: int = 0


def _install(
    monkeypatch: pytest.MonkeyPatch,
    transcript: _Transcript,
    *,
    audio: np.ndarray | None = None,
    stop_on_record: threading.Event | None = None,
) -> _Recorder:
    recorder = _Recorder()

    class _FakeTTS:
        def __init__(self, settings: VoiceSettings) -> None:
            pass

        def speak(self, text: str, language: str, **kwargs: object) -> None:
            recorder.spoken.append((text, language))

    class _FakeSTT:
        def __init__(self, settings: VoiceSettings) -> None:
            pass

        def transcribe(self, samples: np.ndarray) -> _Transcript:
            recorder.transcribed += 1
            return transcript

    def _record(settings: VoiceSettings, stop_event: threading.Event) -> np.ndarray:
        recorder.recordings += 1
        if stop_on_record is not None:
            stop_on_record.set()
        return audio if audio is not None else np.ones(1600, dtype=np.float32)

    def _set_fact(uow: Any, key: str, value: str, *, category: FactCategory, importance: float) -> None:
        recorder.facts.append((key, value, category, importance))

    def _complete(uow: Any) -> None:
        recorder.completed += 1

    monkeypatch.setattr(onboarding, "TextToSpeech", _FakeTTS)
    monkeypatch.setattr(onboarding, "SpeechToText", _FakeSTT)
    monkeypatch.setattr(onboarding.audio_io, "record_until_silence", _record)
    monkeypatch.setattr(onboarding.service_layer, "set_fact", _set_fact)
    monkeypatch.setattr(onboarding.service_layer, "complete_onboarding", _complete)
    monkeypatch.setattr(onboarding, "ProfileUnitOfWork", lambda: object())
    return recorder


def _settings(override: str | None = None) -> VoiceSettings:
    return VoiceSettings(response_language_override=override)


@pytest.mark.parametrize(
    ("detected", "probability", "expected_language"),
    [
        ("ru", 0.95, "ru"),
        ("uk", 0.9, "uk"),
        ("en", 0.99, "en"),
        ("en", 0.2, "ru"),
        ("de", 0.99, "ru"),
        (None, 0.0, "ru"),
    ],
)
def test_onboarding_switches_to_spoken_language(
    monkeypatch: pytest.MonkeyPatch, detected: str | None, probability: float, expected_language: str
) -> None:
    recorder = _install(monkeypatch, _Transcript("  Даниил  ", detected, probability))

    onboarding.run_onboarding(_settings(), threading.Event())

    assert recorder.spoken[0] == (onboarding._GREETING["ru"], "ru")
    assert recorder.spoken[1:] == [
        (onboarding._MANUAL_SETUP_NOTE[expected_language], expected_language),
        (onboarding._CLOSING[expected_language], expected_language),
    ]
    assert recorder.facts == [("name", "Даниил", FactCategory.CORE, 1.0)]
    assert recorder.completed == 1


@pytest.mark.parametrize("override", ["uk", "en"])
def test_response_override_drives_every_phrase(monkeypatch: pytest.MonkeyPatch, override: str) -> None:
    recorder = _install(monkeypatch, _Transcript("Daniil", "ru", 0.99))

    onboarding.run_onboarding(_settings(override), threading.Event())

    assert [language for _, language in recorder.spoken] == [override, override, override]
    assert recorder.spoken[0][0] == onboarding._GREETING[override]


def test_empty_audio_skips_transcription_but_completes(monkeypatch: pytest.MonkeyPatch) -> None:
    recorder = _install(
        monkeypatch, _Transcript("unused", "en", 0.99), audio=np.zeros(0, dtype=np.float32)
    )

    onboarding.run_onboarding(_settings(), threading.Event())

    assert recorder.transcribed == 0
    assert recorder.facts == []
    assert recorder.completed == 1
    assert recorder.spoken[-1] == (onboarding._CLOSING["ru"], "ru")


def test_blank_answer_is_not_stored(monkeypatch: pytest.MonkeyPatch) -> None:
    recorder = _install(monkeypatch, _Transcript("   ", "uk", 0.99))

    onboarding.run_onboarding(_settings(), threading.Event())

    assert recorder.facts == []
    assert recorder.completed == 1
    assert recorder.spoken[-1] == (onboarding._CLOSING["uk"], "uk")


def test_stop_before_first_question_aborts_without_completing(monkeypatch: pytest.MonkeyPatch) -> None:
    recorder = _install(monkeypatch, _Transcript("Даниил", "ru", 0.99))
    stop_event = threading.Event()
    stop_event.set()

    onboarding.run_onboarding(_settings(), stop_event)

    assert recorder.spoken == [(onboarding._GREETING["ru"], "ru")]
    assert recorder.recordings == 0
    assert recorder.completed == 0


def test_stop_during_answer_skips_manual_note_but_still_completes(monkeypatch: pytest.MonkeyPatch) -> None:
    stop_event = threading.Event()
    recorder = _install(monkeypatch, _Transcript("Даниил", "ru", 0.99), stop_on_record=stop_event)

    onboarding.run_onboarding(_settings(), stop_event)

    spoken_texts = [text for text, _ in recorder.spoken]
    assert onboarding._MANUAL_SETUP_NOTE["ru"] not in spoken_texts
    assert recorder.facts == [("name", "Даниил", FactCategory.CORE, 1.0)]
    assert recorder.completed == 1


def test_all_phrase_tables_cover_supported_languages() -> None:
    languages = set(VoiceSettings().supported_languages)

    assert set(onboarding._GREETING) == languages
    assert set(onboarding._CLOSING) == languages
    assert set(onboarding._MANUAL_SETUP_NOTE) == languages
    for question in onboarding._QUESTIONS:
        assert set(question.prompts) == languages
