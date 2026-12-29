from __future__ import annotations

import json
from datetime import UTC, datetime

from pydantic import ValidationError

from core.i18n import t
from core.logger import get_logger
from modules.teleprompter import messages
from modules.teleprompter.domain import Script, ScriptNotFoundError, ScriptSummary, TeleprompterError
from modules.teleprompter.settings import DEFAULT_SETTINGS, PrompterSettings
from modules.teleprompter.uow import TeleprompterUnitOfWork

logger = get_logger(__name__)


def _clean_title(title: str) -> str:
    cleaned = " ".join(title.split())
    if not cleaned:
        raise TeleprompterError(t(messages.TITLE_REQUIRED))
    return cleaned


def _now() -> str:
    return datetime.now(UTC).isoformat()


def list_scripts() -> list[ScriptSummary]:
    with TeleprompterUnitOfWork() as uow:
        return uow.scripts.list_all()


def get_script(script_id: int) -> Script:
    with TeleprompterUnitOfWork() as uow:
        script = uow.scripts.get(script_id)
    if script is None:
        raise ScriptNotFoundError(t(messages.SCRIPT_NOT_FOUND))
    return script


def create_script(title: str, content: str) -> Script:
    draft = Script(id=0, title=_clean_title(title), content=content, updated_at=_now())
    with TeleprompterUnitOfWork() as uow:
        script_id = uow.scripts.add(draft)
        uow.commit()
    return get_script(script_id)


def update_script(script_id: int, title: str, content: str) -> Script:
    script = Script(id=script_id, title=_clean_title(title), content=content, updated_at=_now())
    with TeleprompterUnitOfWork() as uow:
        if not uow.scripts.update(script):
            raise ScriptNotFoundError(t(messages.SCRIPT_NOT_FOUND))
        uow.commit()
    return script


def delete_script(script_id: int) -> None:
    with TeleprompterUnitOfWork() as uow:
        if not uow.scripts.delete(script_id):
            raise ScriptNotFoundError(t(messages.SCRIPT_NOT_FOUND))
        uow.commit()


def load_settings() -> PrompterSettings:
    with TeleprompterUnitOfWork() as uow:
        raw = uow.settings.load()
    if raw is None:
        return DEFAULT_SETTINGS
    defaults = DEFAULT_SETTINGS.model_dump()
    try:
        stored = json.loads(raw)
        keys = {**defaults["keys"], **stored.get("keys", {})}
        return PrompterSettings.model_validate({**defaults, **stored, "keys": keys})
    except (ValidationError, ValueError, TypeError, AttributeError):
        logger.exception("Stored teleprompter settings are damaged, using the defaults")
        return DEFAULT_SETTINGS


def save_settings(settings: PrompterSettings) -> PrompterSettings:
    with TeleprompterUnitOfWork() as uow:
        uow.settings.save(settings.model_dump_json())
        uow.commit()
    return settings
