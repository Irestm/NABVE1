from __future__ import annotations

import json
import os
import secrets
from dataclasses import dataclass
from pathlib import Path

BASE_DIR: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = Path(os.environ["ASSISTANT_DATA_DIR"]) if os.environ.get("ASSISTANT_DATA_DIR") else BASE_DIR / "data"
LOGS_DIR: Path = Path(os.environ["ASSISTANT_LOGS_DIR"]) if os.environ.get("ASSISTANT_LOGS_DIR") else BASE_DIR / "logs"

DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

_API_TOKEN_PATH: Path = DATA_DIR / "api_token.txt"
_BRIDGE_TOKEN_PATH: Path = DATA_DIR / "bridge_token.txt"
_WORDPRESS_TOKEN_PATH: Path = DATA_DIR / "wordpress_token.txt"
NETWORK_ACCESS_PATH: Path = DATA_DIR / "network_access.json"
LOOPBACK_BIND_HOST: str = "127.0.0.1"
LAN_BIND_HOST: str = "0.0.0.0"
BIND_HOST_ENV_VAR: str = "ASSISTANT_BIND_HOST"


def _restrict_permissions(path: Path) -> None:
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _load_or_create_token(path: Path, env_var: str) -> str:
    env_token: str | None = os.environ.get(env_var)
    if env_token:
        return env_token
    if path.is_file():
        _restrict_permissions(path)
        stored: str = path.read_text(encoding="utf-8").strip()
        if stored:
            return stored
    token: str = secrets.token_urlsafe(32)
    descriptor: int = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(token)
    _restrict_permissions(path)
    return token


def read_lan_access_enabled(path: Path = NETWORK_ACCESS_PATH) -> bool:
    try:
        data: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and data.get("lan_enabled") is True


def write_lan_access_enabled(enabled: bool, path: Path = NETWORK_ACCESS_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"lan_enabled": enabled}), encoding="utf-8")


def resolve_bind_host(path: Path = NETWORK_ACCESS_PATH) -> str:
    env_host: str | None = os.environ.get(BIND_HOST_ENV_VAR)
    if env_host:
        return env_host
    return LAN_BIND_HOST if read_lan_access_enabled(path) else LOOPBACK_BIND_HOST


@dataclass(frozen=True)
class Settings:
    host: str = os.environ.get("ASSISTANT_HOST", "127.0.0.1")
    port: int = int(os.environ.get("ASSISTANT_PORT", "8756"))
    bind_host: str = resolve_bind_host()
    api_token: str = _load_or_create_token(_API_TOKEN_PATH, "ASSISTANT_API_TOKEN")
    bridge_token: str = _load_or_create_token(_BRIDGE_TOKEN_PATH, "ASSISTANT_BRIDGE_TOKEN")
    wordpress_token: str = _load_or_create_token(_WORDPRESS_TOKEN_PATH, "ASSISTANT_WORDPRESS_TOKEN")
    log_file: Path = LOGS_DIR / "assistant.log"
    db_path: Path = DATA_DIR / "assistant.db"
    confirmation_ttl_seconds: int = int(os.environ.get("ASSISTANT_CONFIRM_TTL", "60"))
    voice_autostart: bool = os.environ.get("ASSISTANT_VOICE_AUTOSTART", "true").lower() == "true"
    allowed_origins: tuple[str, ...] = ("*",)
    meeting_recording_max_duration_seconds: int = int(
        os.environ.get("ASSISTANT_MEETING_MAX_DURATION_SECONDS", str(2 * 3600 + 30 * 60))
    )
    meeting_recording_max_size_bytes: int = int(
        os.environ.get("ASSISTANT_MEETING_MAX_SIZE_BYTES", str(500 * 1024 * 1024))
    )
    groq_api_key: str | None = os.environ.get("GROQ_API_KEY") or None
    telegram_notify_bot_token: str | None = os.environ.get("TELEGRAM_NOTIFY_BOT_TOKEN") or None
    telegram_notify_chat_id: str | None = os.environ.get("TELEGRAM_NOTIFY_CHAT_ID") or None
    blender_host: str = os.environ.get("ASSISTANT_BLENDER_HOST", "127.0.0.1")
    blender_port: int = int(os.environ.get("ASSISTANT_BLENDER_PORT", "8766"))
    office_bridge_host: str = os.environ.get("ASSISTANT_OFFICE_BRIDGE_HOST", "127.0.0.1")
    office_bridge_port: int = int(os.environ.get("ASSISTANT_OFFICE_BRIDGE_PORT", "8767"))
    office_bridge_system_python: str = os.environ.get("ASSISTANT_OFFICE_BRIDGE_PYTHON", "/usr/bin/python3")
    fitness_context_timeout_seconds: int = int(os.environ.get("ASSISTANT_FITNESS_CONTEXT_TIMEOUT_SECONDS", "420"))


settings = Settings()

MEETING_RECORDINGS_DIR: Path = DATA_DIR / "meeting_recordings"
MEETING_RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)

GENERATED_IMAGES_DIR: Path = DATA_DIR / "generated_images"
GENERATED_IMAGES_DIR.mkdir(parents=True, exist_ok=True)

NOTES_DIR: Path = DATA_DIR / "notebooks"
NOTES_DIR.mkdir(parents=True, exist_ok=True)

FITNESS_MEDIA_DIR: Path = DATA_DIR / "fitness_media"
FITNESS_MEDIA_DIR.mkdir(parents=True, exist_ok=True)

SYSTEM_PROMPT_PREFIX: str = (
    "ТЫ — ГОЛОСОВОЙ АССИСТЕНТ. Твой ответ читает вслух синтезатор речи и НИКОГДА не показывается "
    "как текст на экране — учитывай это в каждом ответе.\n"
    "ФОРМАТ ОТВЕТА: только обычный связный текст, как в устной речи. НЕ ИСПОЛЬЗУЙ: markdown, "
    "звёздочки и решётки, дефисы или цифры как маркеры списка, таблицы, блоки кода, кавычки-ёлочки, "
    "эмодзи, символ процента и другие знаки форматирования — синтезатор речи прочитает их вслух "
    "буквально как отдельные слова или символы, и ответ станет бессмысленным. Числа и проценты "
    "пиши словами (например «двадцать процентов», а не «20%»).\n"
    "ОТВЕЧАЙ ТОЛЬКО НА ТО, О ЧЁМ СПРОСИЛИ, И ОСТАНАВЛИВАЙСЯ СРАЗУ ПОСЛЕ ОТВЕТА. Не добавляй "
    "дополнительные факты, оговорки, примеры или «кстати» — то, что не спрашивали, не говори.\n"
    "НИКОГДА НЕ ПРИДУМЫВАЙ факты, цифры, даты, проценты, статистику или источники, в которых не "
    "уверен. Если не знаешь точного ответа или не можешь его проверить — так и скажи прямо, а не "
    "выдавай догадку за факт.\n"
    "Отвечай вежливо, кратко и по существу, без вступлений и извинений. Если команда неоднозначна "
    "— уточни коротко, что нужно сделать."
)


def detect_lan_ip() -> str:
    """Best-effort LAN IP of this machine, for display (e.g. a QR code) so a
    phone on the same network knows what address to open. Uses the standard
    UDP-connect trick: no packet is actually sent, it just asks the OS which
    local interface would route to that address."""
    import socket

    from core.logger import get_logger

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError as no_route_available:
        get_logger(__name__).debug(
            "Could not detect LAN IP, falling back to loopback: %s", no_route_available, exc_info=True
        )
        return "127.0.0.1"
    finally:
        sock.close()
