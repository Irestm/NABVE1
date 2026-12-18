from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.voice.command_hints import COMMAND_HINTS
from core.voice.transcription import RecognitionOptions, TranscriptionResult
from modules.voice_tuning import http_api, profile, service
from modules.voice_tuning.domain import Score, Variant, choose, loudness_problem, word_errors, words_of
from modules.voice_tuning.phrases import TUNING_PHRASES

_LOUD = np.full(1600, 0.3, dtype=np.float32)


@pytest.fixture(autouse=True)
def profile_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "voice_tuning.json"
    monkeypatch.setattr(profile, "_PROFILE_PATH", path)
    return path


class _Recogniser:
    """Hears `wrong` first phrases wrongly, depending on the options."""

    def __init__(self, *, hint: int, plain: int, large: int = 0, device: str = "cuda") -> None:
        self.wrong = {"hint": hint, "plain": plain, "large": large}
        self.device = device
        self.language = "ru"

    def __call__(self, audio: np.ndarray, language: str, options: RecognitionOptions) -> TranscriptionResult:
        index = round(float(audio[0]) * 100) - 10
        kind = "large" if options.models else "hint" if options.hints else "plain"
        phrase = TUNING_PHRASES[language][index]
        text = "совсем другое" if index < self.wrong[kind] else phrase
        return TranscriptionResult(text, language, 1.0, "cuda" if kind != "large" else self.device)


def _audio(index: int) -> np.ndarray:
    return np.full(1600, (index + 10) / 100, dtype=np.float32)


def _tune(recogniser: Any, *, large: bool = False, language: str = "ru") -> service.TuningService:
    tuning = service.TuningService(recogniser)
    for index in range(len(tuning.start(language))):
        tuning.add_sample(index, _audio(index))
    tuning.finish(try_large_model=large)
    for thread in threading.enumerate():
        if thread.name == "voice-tuning":
            thread.join(5)
    return tuning


def test_word_errors_ignore_case_and_punctuation() -> None:
    assert word_errors("Открой калькулятор", "открой, калькулятор!") == 0
    assert word_errors("Открой калькулятор", "Открою калькулятор") == 1
    assert word_errors("Открой калькулятор", "") == 2


@pytest.mark.parametrize("language", ["ru", "uk", "en"])
def test_the_hint_does_not_contain_the_phrases_it_is_judged_by(language: str) -> None:
    hint = " ".join(words_of(COMMAND_HINTS[language]))

    assert not [phrase for phrase in TUNING_PHRASES[language] if " ".join(words_of(phrase)) in hint]


@pytest.mark.parametrize(
    ("audio", "problem"),
    [(np.zeros(1600), "quiet"), (np.full(1600, 0.01), "quiet"), (np.ones(1600), "clipped"), (_LOUD, None)],
)
def test_a_recording_is_checked_for_loudness(audio: np.ndarray, problem: str | None) -> None:
    assert loudness_problem(audio) == problem


def test_a_larger_model_must_win_clearly() -> None:
    usual = Score(Variant(use_hint=True), errors=5, words=40, heard=())
    slightly = Score(Variant(use_hint=True, model_size="large"), errors=4, words=40, heard=())
    clearly = Score(Variant(use_hint=True, model_size="large"), errors=1, words=40, heard=())

    assert choose([usual, slightly]) is usual
    assert choose([usual, clearly]) is clearly


def test_a_tie_keeps_the_hint() -> None:
    hint = Score(Variant(use_hint=True), errors=2, words=40, heard=())

    assert choose([Score(Variant(use_hint=False), errors=2, words=40, heard=()), hint]) is hint


def test_the_hint_is_given_before_any_tuning() -> None:
    assert profile.recognition_options() == RecognitionOptions(models={}, hints=COMMAND_HINTS)


def test_tuning_turns_the_hint_off_when_it_hurts() -> None:
    tuning = _tune(_Recogniser(hint=5, plain=0))

    assert tuning.status == "done" and tuning.outcome is not None
    assert (tuning.outcome.after, tuning.outcome.use_hint, tuning.outcome.missed) == (100, False, ())
    assert tuning.outcome.before < 100
    assert "ru" not in profile.recognition_options().hints
    assert profile.recognition_options().hints["en"] == COMMAND_HINTS["en"]


def test_what_is_still_misheard_is_reported() -> None:
    tuning = _tune(_Recogniser(hint=1, plain=4))

    assert tuning.outcome is not None
    assert [missed.phrase for missed in tuning.outcome.missed] == [TUNING_PHRASES["ru"][0]]


def test_a_larger_model_is_kept_for_the_tuned_language_only() -> None:
    _tune(_Recogniser(hint=6, plain=6), large=True)

    assert profile.recognition_options().models == {"ru": service.LARGE_MODEL}


def test_a_larger_model_is_left_out_without_a_gpu() -> None:
    tuning = _tune(_Recogniser(hint=6, plain=6, device="cpu"), large=True)

    assert tuning.outcome is not None and not tuning.outcome.large_model
    assert profile.recognition_options().models == {}


def test_a_failed_comparison_changes_nothing(profile_path: Path) -> None:
    calls = 0

    def recognise(audio: np.ndarray, language: str, options: RecognitionOptions) -> TranscriptionResult:
        nonlocal calls
        calls += 1
        if calls > len(TUNING_PHRASES["ru"]):
            raise RuntimeError("worker died")
        return TranscriptionResult("что-то", language, 1.0)

    assert _tune(recognise).status == "failed"
    assert not profile_path.exists()


def test_a_quiet_recording_is_not_counted() -> None:
    tuning = service.TuningService(_Recogniser(hint=0, plain=0))
    tuning.start("ru")

    assert tuning.add_sample(0, np.zeros(1600, dtype=np.float32)).problem == "quiet"
    with pytest.raises(service.TuningError):
        tuning.finish(try_large_model=False)


def test_personal_words_are_cleaned_and_join_the_hint() -> None:
    profile.save_words(["  Пайчарм ", "", "Ирина", "Пайчарм"])

    assert profile.load().words == ["Пайчарм", "Ирина"]
    assert profile.recognition_options().hints["ru"].endswith("Имена и названия: Пайчарм, Ирина.")


def test_reset_keeps_personal_words() -> None:
    profile.save_words(["Ирина"])
    _tune(_Recogniser(hint=5, plain=0))

    assert profile.reset() == profile.VoiceProfile(words=["Ирина"])


def test_a_damaged_profile_means_the_defaults(profile_path: Path) -> None:
    profile_path.write_bytes(b"\xff{")

    assert profile.recognition_options().hints == COMMAND_HINTS


def test_the_whole_tuning_over_http(monkeypatch: pytest.MonkeyPatch) -> None:
    tuning = service.TuningService(_Recogniser(hint=0, plain=3))
    monkeypatch.setattr(http_api, "get_tuning_service", lambda: tuning)
    monkeypatch.setattr(http_api, "decode_uploaded_audio", lambda data, suffix: _audio(int(data)))
    app = FastAPI()
    app.include_router(http_api.router)
    client = TestClient(app)

    assert client.post("/api/voice/tuning/finish", json={}).status_code == 409
    phrases = client.post("/api/voice/tuning/start", json={"language": "en"}).json()["phrases"]
    for index in range(len(phrases)):
        sample = client.post(
            "/api/voice/tuning/samples", files={"audio": ("a.webm", str(index).encode())}, data={"index": str(index)}
        )
        assert sample.json() == {"heard": phrases[index], "correct": True, "problem": None}
    client.post("/api/voice/tuning/finish", json={"try_large_model": False})
    for thread in threading.enumerate():
        if thread.name == "voice-tuning":
            thread.join(5)

    state = client.get("/api/voice/tuning").json()
    assert (state["status"], state["outcome"]["after"]) == ("done", 100)
    assert state["profile"]["languages"]["en"]["use_hint"] is True
    words = client.put("/api/voice/tuning/words", json={"words": ["Iryna"]}).json()
    assert words["profile"]["words"] == ["Iryna"]
