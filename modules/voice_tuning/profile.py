from __future__ import annotations

import json
import os
import threading
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from core.config import DATA_DIR
from core.logger import get_logger
from core.voice.command_hints import COMMAND_HINTS
from core.voice.transcription import RecognitionOptions

logger = get_logger(__name__)

MAX_PERSONAL_WORDS = 30
MAX_WORD_LENGTH = 40

_PROFILE_PATH: Path = DATA_DIR / "voice_tuning.json"
_WORDS_LABEL: dict[str, str] = {"ru": "Имена и названия", "uk": "Імена та назви", "en": "Names"}
_lock = threading.Lock()


class LanguageTuning(BaseModel):
    use_hint: bool = True
    model_size: str | None = None
    accuracy_before: int
    accuracy_after: int
    tuned_at: datetime


class VoiceProfile(BaseModel):
    languages: dict[str, LanguageTuning] = Field(default_factory=dict)
    words: list[str] = Field(default_factory=list)


def load() -> VoiceProfile:
    """An unreadable file means the defaults: recognition has to work."""
    try:
        return VoiceProfile.model_validate_json(_PROFILE_PATH.read_bytes())
    except FileNotFoundError:
        return VoiceProfile()
    except (OSError, ValidationError):
        logger.exception("Could not read the voice tuning at %s; using the defaults", _PROFILE_PATH)
        return VoiceProfile()


def _save(profile: VoiceProfile) -> VoiceProfile:
    _PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = _PROFILE_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(profile.model_dump(mode="json"), ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, _PROFILE_PATH)
    return profile


def save_tuning(language: str, tuning: LanguageTuning) -> VoiceProfile:
    with _lock:
        profile = load()
        return _save(profile.model_copy(update={"languages": {**profile.languages, language: tuning}}))


def save_words(words: list[str]) -> VoiceProfile:
    cleaned = list(dict.fromkeys(" ".join(word.split())[:MAX_WORD_LENGTH] for word in words if word.strip()))
    with _lock:
        return _save(load().model_copy(update={"words": cleaned[:MAX_PERSONAL_WORDS]}))


def reset() -> VoiceProfile:
    """Forgets the tuning; the words were typed in by hand and stay."""
    with _lock:
        return _save(VoiceProfile(words=load().words))


def hint_for(language: str, profile: VoiceProfile, *, use_hint: bool) -> str:
    """Personal words are told to the model even when the general hint is
    off: they were asked for explicitly."""
    words = f"{_WORDS_LABEL[language]}: {', '.join(profile.words)}." if profile.words else ""
    return " ".join(part for part in (COMMAND_HINTS[language] if use_hint else "", words) if part)


def recognition_options() -> RecognitionOptions:
    profile = load()
    hints: dict[str, str] = {}
    for language in COMMAND_HINTS:
        tuning = profile.languages.get(language)
        hint = hint_for(language, profile, use_hint=tuning is None or tuning.use_hint)
        if hint:
            hints[language] = hint
    models = {language: tuning.model_size for language, tuning in profile.languages.items() if tuning.model_size}
    return RecognitionOptions(models=models, hints=hints)
