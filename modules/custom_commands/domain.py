from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from urllib.parse import urlsplit


class ActionType(str, Enum):
    OPEN_LINK = "open_link"
    PLAY_AUDIO = "play_audio"
    OPEN_MEDIA = "open_media"
    LAUNCH_APP = "launch_app"
    # Not executed by this module at all — see
    # modules/custom_commands/dispatcher.py's module docstring and
    # core/voice/pipeline.py's custom-command handling: matching this type
    # substitutes the stored instruction text back into the normal
    # interpret()/plugin/system-command/ai_bridge chain, so it behaves as a
    # personal shortcut for a longer spoken request rather than a direct
    # action.
    TEXT_INSTRUCTION = "text_instruction"


# action_type -> the payload keys considered risky enough to log in full on
# create/update (see service_layer.create_command/update_command) — see the
# ТЗ's "логировать создание/редактирование launch_app и text_instruction".
LOGGED_ACTION_TYPES = (ActionType.LAUNCH_APP, ActionType.TEXT_INSTRUCTION)

ALLOWED_LINK_SCHEMES: frozenset[str] = frozenset({"http", "https"})


def validate_link_url(url: object) -> str:
    if not isinstance(url, str) or not url.strip():
        raise ValueError("Ссылка не указана.")
    candidate = url.strip()
    if any(character.isspace() or ord(character) < 32 for character in candidate):
        raise ValueError("Ссылка не должна содержать пробелы и управляющие символы.")
    try:
        parts = urlsplit(candidate)
    except ValueError as exc:
        raise ValueError(f"Некорректная ссылка: {candidate!r}.") from exc
    if parts.scheme.lower() not in ALLOWED_LINK_SCHEMES or not parts.netloc or not parts.hostname:
        raise ValueError("Ссылка должна начинаться с http:// или https:// и содержать адрес сайта.")
    return candidate


@dataclass
class CustomCommand:
    id: str
    trigger_phrase: str
    action_type: ActionType
    action_payload: dict = field(default_factory=dict)
    created_at: datetime | None = None
