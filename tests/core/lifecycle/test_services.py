from __future__ import annotations

import threading

import pytest

from core.lifecycle.services import OnDemandService, ServiceHealth, ServiceRegistry
from core.lifecycle.worker import PeriodicWorker


class _Worker(PeriodicWorker):
    def __init__(self, failure: Exception | None = None) -> None:
        super().__init__("test-worker", 0.01)
        self.failure: Exception | None = failure
        self.ticked: threading.Event = threading.Event()

    def _tick(self) -> None:
        self.ticked.set()
        if self.failure is not None:
            raise self.failure


class _BrokenStart(_Worker):
    def start(self) -> None:
        raise OSError("no device")


def test_worker_runs_stops_and_can_be_restarted() -> None:
    worker = _Worker()
    for _ in range(2):
        worker.ticked.clear()
        worker.start()
        assert worker.ticked.wait(timeout=5)
        assert worker.is_running
        worker.stop()
        assert not worker.is_running


def test_worker_survives_failing_tick_and_recovers() -> None:
    worker = _Worker(ValueError("boom"))

    worker.run_once()
    assert worker.last_error == "ValueError"

    worker.failure = None
    worker.run_once()
    assert worker.last_error is None


def test_registry_starts_only_autostart_services() -> None:
    registry = ServiceRegistry()
    automatic, manual = _Worker(), _Worker()
    registry.register("automatic", automatic)
    registry.register("manual", manual, autostart=False)

    registry.start_all()
    try:
        assert registry.health() == [ServiceHealth("automatic", "running"), ServiceHealth("manual", "stopped")]
        registry.start("manual")
        assert manual.is_running
    finally:
        for _, stop in registry.shutdown_steps():
            stop()

    assert {entry.state for entry in registry.health()} == {"stopped"}


def test_one_failing_start_does_not_block_the_rest() -> None:
    registry = ServiceRegistry()
    healthy = _Worker()
    registry.register("broken", _BrokenStart())
    registry.register("healthy", healthy)

    registry.start_all()
    healthy.stop()

    assert registry.health()[0] == ServiceHealth("broken", "failed", "OSError")


def test_running_service_with_failing_ticks_is_degraded() -> None:
    registry = ServiceRegistry()
    registry.register("camera", OnDemandService(lambda: True, lambda: None, lambda: "Timeout"), autostart=False)

    assert registry.health() == [ServiceHealth("camera", "degraded", "Timeout")]


def test_duplicate_name_is_rejected() -> None:
    registry = ServiceRegistry()
    registry.register("worker", _Worker())

    with pytest.raises(ValueError, match="already registered"):
        registry.register("worker", _Worker())
