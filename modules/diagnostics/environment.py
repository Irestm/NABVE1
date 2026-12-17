from __future__ import annotations

import os
import platform
import shutil
import sqlite3
import sys
import tomllib
from importlib import metadata
from pathlib import Path

from core.config import BASE_DIR, DATA_DIR
from core.env import EnvSettings, load_env
from core.log_redaction import scrub_secrets
from core.logger import get_logger
from core.migrations import VERSION_TABLE, list_backups
from modules.ai_bridge.providers.keys import KEY_SPECS, read_key
from modules.ai_bridge.providers.router import get_router
from modules.hardware_adaptive.hardware_detector import detect_hardware

logger = get_logger(__name__)

_PACKAGES: tuple[str, ...] = (
    "fastapi",
    "uvicorn",
    "pydantic",
    "torch",
    "faster-whisper",
    "ctranslate2",
    "mediapipe",
    "opencv-contrib-python",
    "numpy",
    "sounddevice",
    "spacy",
    "google-genai",
    "anthropic",
    "openai",
)


def app_version() -> str:
    """The packaged app passes its version in; a source checkout reads its
    own pyproject.toml."""
    configured = load_env().app_version
    if configured:
        return configured
    try:
        project = tomllib.loads((BASE_DIR / "pyproject.toml").read_text(encoding="utf-8"))
        return str(project["project"]["version"])
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return "unknown"


def describe_system() -> dict[str, object]:
    disk = shutil.disk_usage(DATA_DIR)
    return {
        "os": _os_name(),
        "kernel": platform.release(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "session": os.environ.get("XDG_SESSION_TYPE", "unknown"),
        "hardware": dict(detect_hardware()),
        "disk_free_gb": round(disk.free / 1024**3, 1),
        "packages": {name: _package_version(name) for name in _PACKAGES},
    }


def describe_config(settings: EnvSettings | None = None) -> dict[str, object]:
    """Settings that have a default are shown as they are. Optional ones are
    the user's own keys, ids and paths: only whether they are set is told, so
    a secret added later is covered without listing it here."""
    current = settings or load_env()
    described: dict[str, object] = {}
    for name, field in EnvSettings.model_fields.items():
        value = getattr(current, name)
        if field.default is None:
            described[name] = "not set" if value is None else "set"
        else:
            described[name] = scrub_secrets(value) if isinstance(value, str) else value
    return described


def describe_providers() -> dict[str, object]:
    ai_router = get_router()
    config = ai_router.config()
    return {
        "claude_connection": config.claude_connection,
        "chains": {kind: list(names) for kind, names in config.chains.items()},
        "providers": [
            {
                "name": name,
                "enabled": config.is_enabled(name),
                "model": config.models.get(name),
                "key_configured": read_key(name) is not None if name in KEY_SPECS else None,
            }
            for name in ai_router.known_providers()
        ],
    }


def describe_databases() -> dict[str, object]:
    return {
        "databases": [
            {"name": path.name, "size_bytes": path.stat().st_size, "versions": _schema_versions(path)}
            for path in sorted(DATA_DIR.glob("*.db"))
        ],
        "backups": [
            {"database": item.database, "created_at": item.created_at.isoformat(), "size_bytes": item.size_bytes}
            for item in list_backups()
        ],
    }


def _os_name() -> str:
    if sys.platform.startswith("linux"):
        try:
            return platform.freedesktop_os_release().get("PRETTY_NAME", "Linux")
        except OSError:
            return "Linux"
    return platform.platform()


def _package_version(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def _schema_versions(path: Path) -> dict[str, int] | str:
    try:
        connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
        try:
            rows = connection.execute(f"SELECT component, version FROM {VERSION_TABLE}").fetchall()
        finally:
            connection.close()
    except sqlite3.Error as error:
        logger.warning("Could not read schema versions of %s: %s", path.name, error)
        return f"unreadable: {error}"
    return {str(component): int(version) for component, version in rows}
