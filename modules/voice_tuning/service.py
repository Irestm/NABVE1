from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal

import numpy as np

from core.logger import get_logger
from core.voice.config import voice_settings
from core.voice.stt import SpeechToText
from core.voice.transcription import RecognitionOptions, TranscriptionResult
from core.voice.whisper_engine import CUDA_DEVICE
from modules.voice_tuning import profile as profiles
from modules.voice_tuning.domain import MIN_SAMPLES, Score, Variant, choose, loudness_problem, score, word_errors
from modules.voice_tuning.phrases import TUNING_PHRASES

logger = get_logger(__name__)

LARGE_MODEL = "large-v3-turbo"

Status = Literal["idle", "running", "done", "failed"]
Recognise = Callable[[np.ndarray, str, RecognitionOptions], TranscriptionResult]


class TuningError(ValueError):
    pass


@dataclass(frozen=True)
class SampleResult:
    heard: str
    correct: bool
    problem: str | None


@dataclass(frozen=True)
class Missed:
    phrase: str
    heard: str


@dataclass(frozen=True)
class Outcome:
    before: int
    after: int
    use_hint: bool
    large_model: bool
    missed: tuple[Missed, ...]


@dataclass
class _Session:
    language: str
    samples: dict[int, np.ndarray] = field(default_factory=dict)


def _recognise(audio: np.ndarray, language: str, options: RecognitionOptions) -> TranscriptionResult:
    return SpeechToText(voice_settings, options=lambda: options).transcribe(audio, language)


class TuningService:
    """Compares ways of recognising speech on the user's own recordings and
    keeps the best. The recordings live in memory only, until the comparison
    is over or another one begins."""

    def __init__(self, recognise: Recognise = _recognise) -> None:
        self._recognise = recognise
        self._lock = threading.Lock()
        self._session: _Session | None = None
        self._status: Status = "idle"
        self._outcome: Outcome | None = None

    @property
    def status(self) -> Status:
        return self._status

    @property
    def outcome(self) -> Outcome | None:
        return self._outcome

    def start(self, language: str) -> tuple[str, ...]:
        if language not in TUNING_PHRASES:
            raise TuningError(f"Unsupported language: {language}")
        with self._lock:
            self._refuse_while_running()
            self._session = _Session(language)
            self._status, self._outcome = "idle", None
        return TUNING_PHRASES[language]

    def cancel(self) -> None:
        with self._lock:
            self._refuse_while_running()
            self._session = None

    def add_sample(self, index: int, audio: np.ndarray) -> SampleResult:
        """A recording that is too quiet or empty is not kept: it says
        nothing about the voice."""
        with self._lock:
            self._refuse_while_running()
            session = self._session
        if session is None:
            raise TuningError("Tuning has not been started")
        phrases = TUNING_PHRASES[session.language]
        if not 0 <= index < len(phrases):
            raise TuningError(f"No such phrase: {index}")
        problem = loudness_problem(audio)
        if problem == "quiet":
            return SampleResult(heard="", correct=False, problem=problem)
        heard = self._recognise(audio, session.language, profiles.recognition_options()).text
        if not heard.strip():
            return SampleResult(heard="", correct=False, problem="quiet")
        session.samples[index] = audio
        return SampleResult(heard=heard, correct=word_errors(phrases[index], heard) == 0, problem=problem)

    def finish(self, *, try_large_model: bool) -> None:
        """Returns at once: the larger model may have to be downloaded."""
        with self._lock:
            self._refuse_while_running()
            session = self._session
            if session is None or len(session.samples) < MIN_SAMPLES:
                raise TuningError(f"At least {MIN_SAMPLES} phrases are needed")
            self._status = "running"
        threading.Thread(target=self._run, args=(session, try_large_model), name="voice-tuning", daemon=True).start()

    def _refuse_while_running(self) -> None:
        if self._status == "running":
            raise TuningError("Tuning is still running")

    def _run(self, session: _Session, try_large_model: bool) -> None:
        try:
            outcome = self._compare(session, try_large_model)
        except Exception:
            logger.exception("Voice tuning failed")
            with self._lock:
                self._status = "failed"
            return
        with self._lock:
            self._session = None
            self._outcome, self._status = outcome, "done"

    def _compare(self, session: _Session, try_large_model: bool) -> Outcome:
        profile = profiles.load()
        tuning = profile.languages.get(session.language)
        current = Variant(use_hint=tuning.use_hint, model_size=tuning.model_size) if tuning else Variant(use_hint=True)
        variants = list(dict.fromkeys([current, Variant(use_hint=True), Variant(use_hint=False)]))
        scores = [self._score(session, variant, profile) for variant in variants]
        before = scores[0]
        if try_large_model and current.model_size != LARGE_MODEL:
            scores += self._score_large(session, profile)
        best = choose(scores)
        profiles.save_tuning(
            session.language,
            profiles.LanguageTuning(
                use_hint=best.variant.use_hint,
                model_size=best.variant.model_size,
                accuracy_before=before.accuracy,
                accuracy_after=best.accuracy,
                tuned_at=datetime.now(UTC),
            ),
        )
        logger.info("Voice tuning for '%s': %s%% -> %s%%", session.language, before.accuracy, best.accuracy)
        expected = [TUNING_PHRASES[session.language][index] for index in sorted(session.samples)]
        missed = [Missed(phrase, heard) for phrase, heard in zip(expected, best.heard) if word_errors(phrase, heard)]
        return Outcome(
            before=before.accuracy,
            after=best.accuracy,
            use_hint=best.variant.use_hint,
            large_model=best.variant.model_size is not None,
            missed=tuple(missed),
        )

    def _score_large(self, session: _Session, profile: profiles.VoiceProfile) -> list[Score]:
        """The larger model is a bonus: if it can't be had or there is no GPU
        to run it on, the choice is made without it."""
        variant = Variant(use_hint=True, model_size=LARGE_MODEL)
        try:
            probe = next(iter(session.samples.values()))
            if self._recognise(probe, session.language, self._options(session, variant, profile)).device != CUDA_DEVICE:
                logger.info("No GPU for the larger speech model; leaving it out")
                return []
            return [self._score(session, variant, profile)]
        except Exception:
            logger.exception("The larger speech model is unavailable; leaving it out")
            return []

    def _score(self, session: _Session, variant: Variant, profile: profiles.VoiceProfile) -> Score:
        options = self._options(session, variant, profile)
        return score(
            variant,
            [
                (
                    TUNING_PHRASES[session.language][index],
                    self._recognise(session.samples[index], session.language, options).text,
                )
                for index in sorted(session.samples)
            ],
        )

    @staticmethod
    def _options(session: _Session, variant: Variant, profile: profiles.VoiceProfile) -> RecognitionOptions:
        hint = profiles.hint_for(session.language, profile, use_hint=variant.use_hint)
        return RecognitionOptions(
            models={session.language: variant.model_size} if variant.model_size else {},
            hints={session.language: hint} if hint else {},
        )


_service = TuningService()


def get_tuning_service() -> TuningService:
    return _service
