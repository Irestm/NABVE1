from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from core.dispatcher import CommandDispatcher
from core.voice.intent import Command
from modules.delayed_execution import service_layer
from modules.delayed_execution.domain import OVERDUE_GRACE, DelayedCommandStatus
from modules.delayed_execution.uow import DelayedExecutionUnitOfWork

_NOW = datetime(2026, 8, 30, 12, 0, 0)


@pytest.fixture
def uow_factory(tmp_path: Path) -> Callable[[], DelayedExecutionUnitOfWork]:
    return lambda: DelayedExecutionUnitOfWork(db_path=tmp_path / "delayed.db")


def _dispatcher() -> tuple[CommandDispatcher, list[str]]:
    fired: list[str] = []

    async def shutdown(_params: dict[str, Any]) -> dict[str, Any]:
        fired.append("shutdown")
        return {}

    async def open_app(_params: dict[str, Any]) -> dict[str, Any]:
        fired.append("open_app")
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("shutdown", shutdown, dangerous=True, description="")
    dispatcher.register("open_app", open_app, dangerous=False, description="")
    return dispatcher, fired


def _status(factory: Callable[[], DelayedExecutionUnitOfWork], task_id: int) -> DelayedCommandStatus:
    with factory() as uow:
        task = uow.commands.get(task_id)
    assert task is not None
    return task.status


def _schedule(factory: Callable[[], DelayedExecutionUnitOfWork], name: str, run_at: datetime, confirmed: bool) -> int:
    return service_layer.schedule(factory(), Command(name=name, params={}), run_at, name, confirmed)


def test_preconfirmed_shutdown_missed_while_backend_was_off_is_skipped(
    uow_factory: Callable[[], DelayedExecutionUnitOfWork],
) -> None:
    dispatcher, fired = _dispatcher()
    task_id = _schedule(uow_factory, "shutdown", _NOW - timedelta(hours=3), True)

    handled = asyncio.run(service_layer.run_due(uow_factory(), dispatcher, now=_NOW))

    assert handled == 1
    assert fired == []
    assert _status(uow_factory, task_id) is DelayedCommandStatus.SKIPPED
    assert service_layer.list_pending(uow_factory()) == []


def test_skipped_task_never_runs_later(uow_factory: Callable[[], DelayedExecutionUnitOfWork]) -> None:
    dispatcher, fired = _dispatcher()
    task_id = _schedule(uow_factory, "shutdown", _NOW - timedelta(minutes=10), True)

    asyncio.run(service_layer.run_due(uow_factory(), dispatcher, now=_NOW))
    asyncio.run(service_layer.run_due(uow_factory(), dispatcher, now=_NOW + timedelta(days=1)))

    assert fired == []
    assert service_layer.cancel(uow_factory(), task_id) is False
    assert _status(uow_factory, task_id) is DelayedCommandStatus.SKIPPED


def test_harmless_missed_task_is_skipped_too(uow_factory: Callable[[], DelayedExecutionUnitOfWork]) -> None:
    dispatcher, fired = _dispatcher()
    task_id = _schedule(uow_factory, "open_app", _NOW - OVERDUE_GRACE - timedelta(seconds=1), False)

    asyncio.run(service_layer.run_due(uow_factory(), dispatcher, now=_NOW))

    assert fired == []
    assert _status(uow_factory, task_id) is DelayedCommandStatus.SKIPPED


def test_task_late_within_the_grace_still_runs(uow_factory: Callable[[], DelayedExecutionUnitOfWork]) -> None:
    dispatcher, fired = _dispatcher()
    shutdown_id = _schedule(uow_factory, "shutdown", _NOW - OVERDUE_GRACE, True)
    app_id = _schedule(uow_factory, "open_app", _NOW - timedelta(seconds=5), False)

    asyncio.run(service_layer.run_due(uow_factory(), dispatcher, now=_NOW))

    assert fired == ["shutdown", "open_app"]
    assert _status(uow_factory, shutdown_id) is DelayedCommandStatus.DONE
    assert _status(uow_factory, app_id) is DelayedCommandStatus.DONE


def test_missed_and_due_tasks_in_one_tick(uow_factory: Callable[[], DelayedExecutionUnitOfWork]) -> None:
    dispatcher, fired = _dispatcher()
    missed = _schedule(uow_factory, "shutdown", _NOW - timedelta(hours=1), True)
    due = _schedule(uow_factory, "open_app", _NOW, False)
    future = _schedule(uow_factory, "open_app", _NOW + timedelta(minutes=1), False)

    asyncio.run(service_layer.run_due(uow_factory(), dispatcher, now=_NOW))

    assert fired == ["open_app"]
    assert _status(uow_factory, missed) is DelayedCommandStatus.SKIPPED
    assert _status(uow_factory, due) is DelayedCommandStatus.DONE
    assert _status(uow_factory, future) is DelayedCommandStatus.PENDING
