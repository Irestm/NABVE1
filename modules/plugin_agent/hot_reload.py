from __future__ import annotations

from typing import Any

from modules.plugin_agent.plugin_loader import start_hot_reload

_STOP_JOIN_TIMEOUT_SECONDS = 5.0


class PluginHotReloader:
    def __init__(self) -> None:
        self._observer: Any | None = None

    @property
    def is_running(self) -> bool:
        return self._observer is not None and self._observer.is_alive()

    @property
    def last_error(self) -> str | None:
        if self._observer is not None and not self._observer.is_alive():
            return "ObserverExited"
        return None

    def start(self) -> None:
        if not self.is_running:
            self._observer = start_hot_reload()

    def stop(self) -> None:
        if self._observer is None:
            return
        self._observer.stop()
        self._observer.join(timeout=_STOP_JOIN_TIMEOUT_SECONDS)
        self._observer = None
