from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class InvalidEnvironmentError(RuntimeError):
    pass


class EnvSettings(BaseSettings):
    """Every environment variable the backend accepts as configuration.
    Process-to-process variables (supervisor and GPU worker handshakes,
    bridge tokens passed to children) and OS facts (PATH, DISPLAY) are not
    settings and stay next to the code that owns them."""

    model_config = SettingsConfigDict(
        case_sensitive=True, env_ignore_empty=True, extra="ignore", frozen=True, hide_input_in_errors=True
    )

    data_dir: Path | None = Field(default=None, validation_alias="ASSISTANT_DATA_DIR")
    logs_dir: Path | None = Field(default=None, validation_alias="ASSISTANT_LOGS_DIR")

    app_version: str | None = Field(default=None, validation_alias="ASSISTANT_APP_VERSION")

    host: str = Field(default="127.0.0.1", validation_alias="ASSISTANT_HOST")
    port: int = Field(default=8756, ge=1, le=65535, validation_alias="ASSISTANT_PORT")
    bind_host: str | None = Field(default=None, validation_alias="ASSISTANT_BIND_HOST")
    api_docs: bool = Field(default=False, validation_alias="ASSISTANT_API_DOCS")
    api_token: str | None = Field(default=None, validation_alias="ASSISTANT_API_TOKEN")
    bridge_token: str | None = Field(default=None, validation_alias="ASSISTANT_BRIDGE_TOKEN")
    wordpress_token: str | None = Field(default=None, validation_alias="ASSISTANT_WORDPRESS_TOKEN")

    confirmation_ttl_seconds: int = Field(default=60, ge=1, validation_alias="ASSISTANT_CONFIRM_TTL")
    voice_autostart: bool = Field(default=True, validation_alias="ASSISTANT_VOICE_AUTOSTART")
    meeting_recording_max_duration_seconds: int = Field(
        default=2 * 3600 + 30 * 60, ge=1, validation_alias="ASSISTANT_MEETING_MAX_DURATION_SECONDS"
    )
    meeting_recording_max_size_bytes: int = Field(
        default=500 * 1024 * 1024, ge=1, validation_alias="ASSISTANT_MEETING_MAX_SIZE_BYTES"
    )
    fitness_context_timeout_seconds: int = Field(
        default=420, ge=0, validation_alias="ASSISTANT_FITNESS_CONTEXT_TIMEOUT_SECONDS"
    )
    on_battery: bool = Field(default=False, validation_alias="ASSISTANT_ON_BATTERY")

    blender_host: str = Field(default="127.0.0.1", validation_alias="ASSISTANT_BLENDER_HOST")
    blender_port: int = Field(default=8766, ge=1, le=65535, validation_alias="ASSISTANT_BLENDER_PORT")
    office_bridge_host: str = Field(default="127.0.0.1", validation_alias="ASSISTANT_OFFICE_BRIDGE_HOST")
    office_bridge_port: int = Field(default=8767, ge=1, le=65535, validation_alias="ASSISTANT_OFFICE_BRIDGE_PORT")
    office_bridge_system_python: str = Field(
        default="/usr/bin/python3", validation_alias="ASSISTANT_OFFICE_BRIDGE_PYTHON"
    )
    stockfish_path: str = Field(default="stockfish", validation_alias="ASSISTANT_STOCKFISH_PATH")
    ollama_url: str = Field(default="http://127.0.0.1:11434", validation_alias="ASSISTANT_OLLAMA_URL")
    chrome_cdp_port: int = Field(default=9222, ge=1, le=65535, validation_alias="ASSISTANT_CHROME_CDP_PORT")
    ai_bridge_try_headless: bool = Field(default=False, validation_alias="ASSISTANT_AI_BRIDGE_TRY_HEADLESS")

    gmail_client_id: str | None = Field(default=None, validation_alias="ASSISTANT_GMAIL_CLIENT_ID")
    gmail_client_secret: str | None = Field(default=None, validation_alias="ASSISTANT_GMAIL_CLIENT_SECRET")
    telegram_notify_bot_token: str | None = Field(default=None, validation_alias="TELEGRAM_NOTIFY_BOT_TOKEN")
    telegram_notify_chat_id: str | None = Field(default=None, validation_alias="TELEGRAM_NOTIFY_CHAT_ID")

    wake_word: str = Field(default="ассистент", validation_alias="ASSISTANT_WAKE_WORD")
    wake_word_backend: Literal["keyword", "porcupine"] = Field(
        default="keyword", validation_alias="ASSISTANT_WAKE_WORD_BACKEND"
    )
    porcupine_access_key: str | None = Field(default=None, validation_alias="PORCUPINE_ACCESS_KEY")
    porcupine_keyword_path: str | None = Field(default=None, validation_alias="PORCUPINE_KEYWORD_PATH")
    whisper_model_size: str = Field(default="small", validation_alias="ASSISTANT_WHISPER_MODEL")
    whisper_wake_model_size: str = Field(default="tiny", validation_alias="ASSISTANT_WHISPER_WAKE_MODEL")
    whisper_device: str = Field(default="auto", validation_alias="ASSISTANT_WHISPER_DEVICE")
    whisper_compute_type: str = Field(default="int8", validation_alias="ASSISTANT_WHISPER_COMPUTE")
    forced_language: str | None = Field(default=None, validation_alias="ASSISTANT_FORCED_LANGUAGE")
    response_language_override: str | None = Field(
        default=None, validation_alias="ASSISTANT_RESPONSE_LANGUAGE_OVERRIDE"
    )
    silero_speaker: str = Field(default="eugene", validation_alias="ASSISTANT_SILERO_SPEAKER")
    command_silence_timeout_seconds: float = Field(
        default=3.5, gt=0, validation_alias="ASSISTANT_COMMAND_SILENCE_TIMEOUT"
    )
    command_max_seconds: float = Field(default=90.0, gt=0, validation_alias="ASSISTANT_COMMAND_MAX_SECONDS")
    confirmation_max_seconds: float = Field(default=2.5, gt=0, validation_alias="ASSISTANT_CONFIRMATION_MAX_SECONDS")
    confirmation_silence_seconds: float = Field(default=0.8, gt=0, validation_alias="ASSISTANT_CONFIRMATION_SILENCE")
    confirmation_onset_seconds: float = Field(default=8.0, gt=0, validation_alias="ASSISTANT_CONFIRMATION_ONSET")
    follow_up_window_seconds: float = Field(default=5.0, ge=0, validation_alias="ASSISTANT_FOLLOW_UP_WINDOW_SECONDS")
    vad_aggressiveness: int = Field(default=2, ge=0, le=3, validation_alias="ASSISTANT_VAD_AGGRESSIVENESS")
    wake_gate_min_voiced_ratio: float = Field(
        default=0.05, ge=0, le=1, validation_alias="ASSISTANT_WAKE_GATE_MIN_VOICED_RATIO"
    )

    gesture_debug: bool = Field(default=False, validation_alias="NABVE_GESTURE_DEBUG")
    gesture_diag: bool = Field(default=True, validation_alias="NABVE_GESTURE_DIAG")
    gesture_gpu: bool = Field(default=False, validation_alias="NABVE_GESTURE_GPU")
    gesture_mp_mode: Literal["video", "image"] = Field(default="video", validation_alias="NABVE_GESTURE_MP_MODE")
    gesture_click_hull: bool = Field(default=False, validation_alias="NABVE_GESTURE_CLICK_HULL")
    gesture_scroll_invert: bool = Field(default=False, validation_alias="NABVE_GESTURE_SCROLL_INVERT")
    gesture_bone_fit: bool = Field(default=True, validation_alias="NABVE_GESTURE_BONE_FIT")
    gesture_adaptive_exposure: bool = Field(default=True, validation_alias="NABVE_GESTURE_ADAPTIVE_EXPOSURE")
    gesture_exposure: int | Literal["auto", "off", "no", "false"] = Field(
        default=320, validation_alias="NABVE_GESTURE_EXPOSURE"
    )

    gemini_api_key: str | None = Field(default=None, validation_alias="GEMINI_API_KEY")
    anthropic_api_key: str | None = Field(default=None, validation_alias="ANTHROPIC_API_KEY")
    openai_api_key: str | None = Field(default=None, validation_alias="OPENAI_API_KEY")
    deepseek_api_key: str | None = Field(default=None, validation_alias="DEEPSEEK_API_KEY")
    groq_api_key: str | None = Field(default=None, validation_alias="GROQ_API_KEY")


def load_env() -> EnvSettings:
    try:
        return EnvSettings()
    except ValidationError as invalid:
        problems: str = "; ".join(
            f"{'.'.join(str(part) for part in error['loc'][:1])}: {error['msg']}" for error in invalid.errors()
        )
        raise InvalidEnvironmentError(f"Invalid environment variables: {problems}") from None


env: EnvSettings = load_env()
