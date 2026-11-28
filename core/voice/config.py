from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from core.config import DATA_DIR
from core.logger import get_logger

VOICES_DIR: Path = DATA_DIR / "voices"

logger = get_logger(__name__)


@dataclass(frozen=True)
class VoiceSettings:
    wake_word: str = os.environ.get("ASSISTANT_WAKE_WORD", "ассистент")
    sample_rate: int = 16000

    whisper_model_size: str = os.environ.get("ASSISTANT_WHISPER_MODEL", "small")
    whisper_wake_model_size: str = os.environ.get("ASSISTANT_WHISPER_WAKE_MODEL", "tiny")
    whisper_device: str = os.environ.get("ASSISTANT_WHISPER_DEVICE") or "auto"
    whisper_compute_type: str = os.environ.get("ASSISTANT_WHISPER_COMPUTE", "int8")

    supported_languages: tuple[str, ...] = ("ru", "uk", "en")
    fallback_language: str = "ru"
    language_confidence_threshold: float = 0.6

    forced_language: str | None = os.environ.get("ASSISTANT_FORCED_LANGUAGE") or None
    response_language_override: str | None = (
        os.environ.get("ASSISTANT_RESPONSE_LANGUAGE_OVERRIDE")
        or os.environ.get("ASSISTANT_FORCED_LANGUAGE")
        or None
    )

    piper_voice_models: dict[str, Path] = field(
        default_factory=lambda: {
            "ru": VOICES_DIR / "ru.onnx",
            "uk": VOICES_DIR / "uk.onnx",
            "en": VOICES_DIR / "en.onnx",
        }
    )
    silero_ru_model_path: Path = VOICES_DIR / "silero_ru_v3.pt"
    silero_ru_speaker: str = os.environ.get("ASSISTANT_SILERO_SPEAKER", "eugene")

    command_silence_timeout_seconds: float = float(
        os.environ.get("ASSISTANT_COMMAND_SILENCE_TIMEOUT", "3.5")
    )
    command_max_seconds: float = float(os.environ.get("ASSISTANT_COMMAND_MAX_SECONDS", "90.0"))
    confirmation_max_seconds: float = float(os.environ.get("ASSISTANT_CONFIRMATION_MAX_SECONDS", "2.5"))
    confirmation_silence_seconds: float = float(os.environ.get("ASSISTANT_CONFIRMATION_SILENCE", "0.8"))
    confirmation_onset_seconds: float = float(os.environ.get("ASSISTANT_CONFIRMATION_ONSET", "8.0"))
    follow_up_window_seconds: float = float(
        os.environ.get("ASSISTANT_FOLLOW_UP_WINDOW_SECONDS", "5.0")
    )
    vad_aggressiveness: int = int(os.environ.get("ASSISTANT_VAD_AGGRESSIVENESS", "2"))
    wake_word_check_interval_seconds: float = 1.0
    wake_gate_min_voiced_ratio: float = float(os.environ.get("ASSISTANT_WAKE_GATE_MIN_VOICED_RATIO", "0.05"))

    wake_word_backend: str = os.environ.get("ASSISTANT_WAKE_WORD_BACKEND", "keyword")
    porcupine_access_key: str | None = os.environ.get("PORCUPINE_ACCESS_KEY")
    porcupine_keyword_path: str | None = os.environ.get("PORCUPINE_KEYWORD_PATH")

    def __post_init__(self) -> None:
        if (
            self.response_language_override is not None
            and self.response_language_override not in self.supported_languages
        ):
            logger.warning(
                "response_language_override=%r is not one of supported_languages=%r; "
                "ignoring it (falling back to the detected input language). Check "
                "ASSISTANT_RESPONSE_LANGUAGE_OVERRIDE / ASSISTANT_FORCED_LANGUAGE.",
                self.response_language_override,
                self.supported_languages,
            )
            object.__setattr__(self, "response_language_override", None)


voice_settings = VoiceSettings()
