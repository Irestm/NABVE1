from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from core.config import DATA_DIR
from core.env import env
from core.logger import get_logger

VOICES_DIR: Path = DATA_DIR / "voices"

logger = get_logger(__name__)


@dataclass(frozen=True)
class VoiceSettings:
    wake_word: str = env.wake_word
    sample_rate: int = 16000

    whisper_model_size: str = env.whisper_model_size
    whisper_wake_model_size: str = env.whisper_wake_model_size
    whisper_device: str = env.whisper_device
    whisper_compute_type: str = env.whisper_compute_type

    supported_languages: tuple[str, ...] = ("ru", "uk", "en")
    fallback_language: str = "ru"
    language_confidence_threshold: float = 0.6

    forced_language: str | None = env.forced_language
    response_language_override: str | None = env.response_language_override or env.forced_language

    piper_voice_models: dict[str, Path] = field(
        default_factory=lambda: {
            "ru": VOICES_DIR / "ru.onnx",
            "uk": VOICES_DIR / "uk.onnx",
            "en": VOICES_DIR / "en.onnx",
        }
    )
    silero_ru_model_path: Path = VOICES_DIR / "silero_ru_v3.pt"
    silero_ru_speaker: str = env.silero_speaker

    command_silence_timeout_seconds: float = env.command_silence_timeout_seconds
    command_max_seconds: float = env.command_max_seconds
    confirmation_max_seconds: float = env.confirmation_max_seconds
    confirmation_silence_seconds: float = env.confirmation_silence_seconds
    confirmation_onset_seconds: float = env.confirmation_onset_seconds
    follow_up_window_seconds: float = env.follow_up_window_seconds
    vad_aggressiveness: int = env.vad_aggressiveness
    wake_word_check_interval_seconds: float = 1.0
    wake_gate_min_voiced_ratio: float = env.wake_gate_min_voiced_ratio

    wake_word_backend: str = env.wake_word_backend
    porcupine_access_key: str | None = env.porcupine_access_key
    porcupine_keyword_path: str | None = env.porcupine_keyword_path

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
