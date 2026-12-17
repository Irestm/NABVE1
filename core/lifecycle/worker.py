from __future__ import annotations

import threading
from abc import ABC, abstractmethod

from core.logger import get_logger

logger = get_logger(__name__)

_STOP_JOIN_TIMEOUT_SECONDS = 5.0


class PeriodicWorker(ABC):
    """Daemon thread that calls _tick() every interval_seconds until
    stopped. A failing tick is logged and remembered in last_error, never
    kills the thread; the next successful tick clears it."""

    def __init__(self, thread_name: str, interval_seconds: float) -> None:
        self._thread_name = thread_name
        self._interval_seconds = interval_seconds
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_error: str | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def last_error(self) -> str | None:
        return self._last_error

    def start(self) -> None:
        if self.is_running:
            return
        self._stop_event.clear()
        self._last_error = None
        self._thread = threading.Thread(target=self._run, daemon=True, name=self._thread_name)
        self._thread.start()
        logger.info("%s started (interval=%ss)", self._thread_name, self._interval_seconds)

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=_STOP_JOIN_TIMEOUT_SECONDS)
            self._thread = None
            logger.info("%s stopped", self._thread_name)

    def run_once(self) -> None:
        try:
            self._tick()
        except Exception as error:
            self._last_error = type(error).__name__
            logger.exception("%s tick failed", self._thread_name)
        else:
            self._last_error = None

    def _run(self) -> None:
        while not self._stop_event.is_set():
            self.run_once()
            self._stop_event.wait(self._interval_seconds)

    @abstractmethod
    def _tick(self) -> None: ...
