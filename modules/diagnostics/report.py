from __future__ import annotations

import io
import json
import zipfile
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from core.config import settings
from core.env import EnvSettings, load_env
from core.lifecycle.services import ServiceHealth
from core.log_redaction import hide_quoted
from core.logger import get_logger
from modules.ai_bridge.providers.keys import KEY_SPECS, read_key
from modules.diagnostics import environment
from modules.diagnostics.log_export import Cleaner, export_logs

logger = get_logger(__name__)

_README = """Отчёт диагностики NABVE1

report.json — версии, настройки, состояние служб, базы данных.
logs/       — последние записи журнала каждого процесса, одна запись на строку.

Ключи, токены, пароли, адреса почты, телефоны и путь к домашней папке вырезаны.
{content}
Отчёт никуда не отправляется сам. Перед отправкой откройте файлы и проверьте их.
"""
_CONTENT_HIDDEN = (
    "Фразы, тексты сообщений и параметры команд заменены на «скрыто». Отдельные слова латиницей могли остаться."
)
_CONTENT_INCLUDED = "По вашему выбору в журнал ВКЛЮЧЕНЫ ваши фразы, тексты сообщений и параметры команд."


def build_report(services: list[ServiceHealth], *, include_content: bool) -> bytes:
    clean = Cleaner(_known_secrets(), Path.home())
    sections: dict[str, Callable[[], object]] = {
        "system": environment.describe_system,
        "config": environment.describe_config,
        "providers": environment.describe_providers,
        "storage": environment.describe_databases,
        "services": lambda: [asdict(service) for service in services],
    }
    report: dict[str, object] = {
        "app_version": environment.app_version(),
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "content_included": include_content,
    }
    for name, describe in sections.items():
        report[name] = _section(name, describe)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "README.txt", _README.format(content=_CONTENT_INCLUDED if include_content else _CONTENT_HIDDEN)
        )
        archive.writestr(
            "report.json",
            json.dumps(_clean_strings(report, clean, hide=not include_content), ensure_ascii=False, indent=2),
        )
        for log_file in sorted(settings.log_file.parent.glob("*.jsonl")):
            archive.writestr(f"logs/{log_file.name}", export_logs(log_file, clean, include_content=include_content))
    return buffer.getvalue()


def _section(name: str, describe: Callable[[], object]) -> object:
    """A report is needed most when something is broken, so one failing
    section must not cost the rest."""
    try:
        return describe()
    except Exception as error:
        logger.exception("Diagnostics section %s failed", name)
        return {"error": f"{type(error).__name__}: {error}"}


def _clean_strings(value: object, clean: Cleaner, *, hide: bool) -> object:
    if isinstance(value, str):
        return clean(hide_quoted(value) if hide else value)
    if isinstance(value, dict):
        return {key: _clean_strings(item, clean, hide=hide) for key, item in value.items()}
    if isinstance(value, list):
        return [_clean_strings(item, clean, hide=hide) for item in value]
    return value


def _known_secrets() -> list[str]:
    env = load_env()
    optional = [
        getattr(env, name)
        for name, field in EnvSettings.model_fields.items()
        if field.default is None and name not in {"app_version", "bind_host", "forced_language"}
    ]
    candidates = [
        settings.api_token,
        settings.bridge_token,
        settings.wordpress_token,
        *optional,
        *(_stored_key(name) for name in KEY_SPECS),
    ]
    return [value for value in candidates if isinstance(value, str)]


def _stored_key(name: str) -> str | None:
    try:
        return read_key(name)
    except Exception:
        logger.exception("Could not read the %s key to redact it", name)
        return None
