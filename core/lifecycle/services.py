from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Protocol

from core.lifecycle.shutdown import ShutdownStep
from core.logger import get_logger

logger = get_logger(__name__)

ServiceState = Literal["running", "stopped", "degraded", "failed"]


class BackgroundService(Protocol):
    @property
    def is_running(self) -> bool: ...

    @property
    def last_error(self) -> str | None: ...

    def start(self) -> object: ...

    def stop(self) -> object: ...


@dataclass(frozen=True)
class OnDemandService:
    """Adapter for components that start themselves when first needed: the
    registry only reports their state and stops them."""

    running: Callable[[], bool]
    stopper: Callable[[], object]
    error: Callable[[], str | None] = lambda: None

    @property
    def is_running(self) -> bool:
        return self.running()

    @property
    def last_error(self) -> str | None:
        return self.error()

    def start(self) -> None:
        return None

    def stop(self) -> None:
        self.stopper()


@dataclass(frozen=True)
class ServiceHealth:
    name: str
    state: ServiceState
    error: str | None = None


class ServiceRegistry:
    """Single list of everything that keeps running behind the API. Services
    registered with autostart=False are started by their owner via start()."""

    def __init__(self) -> None:
        self._services: dict[str, BackgroundService] = {}
        self._autostart: list[str] = []
        self._start_errors: dict[str, str] = {}

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(self._services)

    def register(self, name: str, service: BackgroundService, *, autostart: bool = True) -> None:
        if name in self._services:
            raise ValueError(f"Background service '{name}' is already registered")
        self._services[name] = service
        if autostart:
            self._autostart.append(name)

    def start(self, name: str) -> None:
        self._start_errors.pop(name, None)
        try:
            self._services[name].start()
        except Exception as error:
            self._start_errors[name] = type(error).__name__
            logger.exception("Background service '%s' failed to start", name)

    def start_all(self) -> None:
        for name in self._autostart:
            self.start(name)

    def shutdown_steps(self) -> list[ShutdownStep]:
        return [(name, service.stop) for name, service in self._services.items()]

    def health(self) -> list[ServiceHealth]:
        return [self._health_of(name, service) for name, service in self._services.items()]

    def _health_of(self, name: str, service: BackgroundService) -> ServiceHealth:
        running = service.is_running
        error = service.last_error or (None if running else self._start_errors.get(name))
        if error is None:
            return ServiceHealth(name, "running" if running else "stopped")
        return ServiceHealth(name, "degraded" if running else "failed", error)
