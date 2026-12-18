from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from core.dispatcher import CommandDispatcher
from core.message_bus import MessageBus
from core.voice.intent import Command
from modules.delayed_execution import notification_adapter, service_layer
from modules.delayed_execution.events import DelayedCommandFinished
from modules.delayed_execution.uow import DelayedExecutionUnitOfWork

_NOW = datetime(2026, 12, 18, 15, 0)


def _outcome(db_path: Path, command: str, run_at: datetime) -> list[str]:
    async def works(params: dict[str, Any]) -> dict[str, Any]:
        return {}

    async def breaks(params: dict[str, Any]) -> dict[str, Any]:
        raise ValueError("Нет сети.")

    dispatcher = CommandDispatcher()
    dispatcher.register("works", works)
    dispatcher.register("breaks", breaks)
    received: list[str] = []

    async def listen(event: DelayedCommandFinished) -> None:
        received.append(event.message)

    bus = MessageBus()
    bus.subscribe(DelayedCommandFinished, listen)
    service_layer.schedule(DelayedExecutionUnitOfWork(db_path=db_path), Command(command, {}), run_at, "включи свет")
    asyncio.run(service_layer.run_due(DelayedExecutionUnitOfWork(db_path=db_path), dispatcher, now=_NOW, bus=bus))
    return received


def test_user_hears_that_a_task_is_done(tmp_db_path: Path) -> None:
    assert _outcome(tmp_db_path, "works", _NOW) == ["Отложенная задача «включи свет» выполнена."]


def test_user_hears_why_a_task_failed(tmp_db_path: Path) -> None:
    (message,) = _outcome(tmp_db_path, "breaks", _NOW)

    assert message.startswith("Не удалось выполнить отложенную задачу «включи свет».")
    assert "Нет сети." in message


def test_user_hears_that_a_task_was_skipped(tmp_db_path: Path) -> None:
    (message,) = _outcome(tmp_db_path, "works", _NOW - timedelta(hours=1))

    assert "пропущена" in message


def test_nothing_is_said_before_the_time_comes(tmp_db_path: Path) -> None:
    assert _outcome(tmp_db_path, "works", _NOW + timedelta(minutes=1)) == []


def test_desktop_notification_failure_is_contained(monkeypatch: pytest.MonkeyPatch) -> None:
    shown: list[tuple[str, str]] = []

    def broken(title: str, message: str) -> None:
        shown.append((title, message))
        raise RuntimeError("no notify-send")

    monkeypatch.setattr(notification_adapter, "notify", broken)
    asyncio.run(notification_adapter.send_desktop_notification(DelayedCommandFinished(task_id=1, message="Готово.")))

    assert shown == [("Отложенная задача", "Готово.")]
