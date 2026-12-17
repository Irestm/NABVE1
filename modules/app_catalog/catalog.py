from __future__ import annotations

import platform
import threading
import time
from collections.abc import Callable

from core.logger import get_logger
from modules.app_catalog.domain import InstalledApp

logger = get_logger(__name__)

_CACHE_TTL_SECONDS = 300.0

_lock = threading.Lock()
_cache: list[InstalledApp] | None = None
_cached_at = 0.0


def _scan() -> list[InstalledApp]:
    system = platform.system()
    scan: Callable[[], list[InstalledApp]]
    if system == "Linux":
        from modules.app_catalog.linux import list_installed_apps as linux_scan

        scan = linux_scan
    elif system == "Windows":
        from modules.app_catalog.windows import list_installed_apps as windows_scan

        scan = windows_scan
    else:
        logger.info("No app catalog scanner for OS '%s'; open_app resolution will have no local candidates", system)
        return []

    try:
        return scan()
    except Exception:
        logger.warning("Failed to scan installed applications", exc_info=True)
        return []


def list_installed_apps(*, force_refresh: bool = False) -> list[InstalledApp]:
    """All installed apps/games this process could find on the local
    machine (see modules/app_catalog/{linux,windows}.py), cached for
    _CACHE_TTL_SECONDS. `force_refresh=True` bypasses the cache — useful
    right after installing something new, not needed for normal use."""
    global _cache, _cached_at
    with _lock:
        now = time.monotonic()
        if not force_refresh and _cache is not None and (now - _cached_at) < _CACHE_TTL_SECONDS:
            return _cache
        _cache = _scan()
        _cached_at = now
        logger.info("App catalog scan found %d installed application(s)", len(_cache))
        return _cache


def find_launch_argv(launch_target: str) -> tuple[str, ...] | None:
    for app in list_installed_apps():
        if app.launch_target == launch_target and app.launch_argv:
            return app.launch_argv
    return None
