from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from core.dispatcher import CommandDispatcher
from core.message_bus import MessageBus
from core.models import CommandStatus
from core.voice.intent import Command
from modules.delayed_execution import handlers as handlers_module
from modules.delayed_execution import service_layer
from modules.delayed_execution.command_parser import UnclearDelay, extract_delay
from modules.delayed_execution.domain import DelayedCommand, DelayedCommandStatus
from modules.delayed_execution.messages import postpone_text, when_text
from modules.delayed_execution.scheduler import DelayedCommandRunner
from modules.delayed_execution.uow import DelayedExecutionUnitOfWork

_NOW = datetime(2026, 8, 30, 12, 0, 0)


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "delayed.db"


@pytest.fixture
def uow_factory(db_path: Path) -> Callable[[], DelayedExecutionUnitOfWork]:
    return lambda: DelayedExecutionUnitOfWork(db_path=db_path)


@pytest.fixture
def patched_handlers(
    monkeypatch: pytest.MonkeyPatch, uow_factory: Callable[[], DelayedExecutionUnitOfWork]
) -> Callable[[], DelayedExecutionUnitOfWork]:
    monkeypatch.setattr(handlers_module, "DelayedExecutionUnitOfWork", uow_factory)
    return uow_factory


def _schedule(
    factory: Callable[[], DelayedExecutionUnitOfWork],
    name: str,
    run_at: datetime,
    text: str = "x",
    pre_confirmed: bool = False,
) -> int:
    return service_layer.schedule(factory(), Command(name=name, params={}), run_at, text, pre_confirmed)


def _recording_dispatcher(dangerous: bool = False) -> tuple[CommandDispatcher, list[dict[str, Any]]]:
    fired: list[dict[str, Any]] = []

    async def _handler(params: dict[str, Any]) -> dict[str, Any]:
        fired.append(params)
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("act", _handler, dangerous=dangerous, description="")
    return dispatcher, fired


@pytest.mark.parametrize(
    ("text", "remainder", "delta", "spoken"),
    [
        ("сделай скриншот через полчаса", "сделай скриншот", timedelta(minutes=30), "30 мин"),
        ("сверни окно через полминуты", "сверни окно", timedelta(seconds=30), "30 с"),
        ("відкрий браузер через 5 хвилин", "відкрий браузер", timedelta(minutes=5), "5 мин"),
        ("выключи компьютер через 2 часа", "выключи компьютер", timedelta(hours=2), "2 ч"),
        ("open it in 1 hour", "open it", timedelta(hours=1), "час"),
        ("открой почту через минуту", "открой почту", timedelta(minutes=1), "1 мин"),
        ("открой почту через 10 мин", "открой почту", timedelta(minutes=10), "10 мин"),
    ],
)
def test_extract_delay_relative_forms(text: str, remainder: str, delta: timedelta, spoken: str) -> None:
    spec = extract_delay(text, "ru", now=_NOW)

    assert spec is not None
    assert spec.remainder == remainder
    assert spec.run_at == _NOW + delta
    assert when_text(spec, "ru") == f"через {spoken}"


def test_extract_delay_absolute_with_minutes_and_ukrainian() -> None:
    ru = extract_delay("открой почту в 18:30 часов", "ru", now=_NOW)
    uk = extract_delay("вимкни світло о 9 годині", "uk", now=_NOW)

    assert ru is not None and ru.run_at == datetime(2026, 8, 30, 18, 30)
    assert when_text(ru, "ru") == "в 18:30"
    assert postpone_text(ru, "ru") == "на 18:30"
    assert when_text(ru, "uk") == "о 18:30"
    assert when_text(ru, "en") == "at 18:30"
    assert uk is not None and uk.run_at == datetime(2026, 8, 31, 9, 0)


def test_extract_delay_exact_current_minute_rolls_to_tomorrow() -> None:
    spec = extract_delay("открой почту в 12 часов", "ru", now=_NOW)

    assert spec is not None
    assert spec.run_at == datetime(2026, 8, 31, 12, 0)


def test_extract_delay_relative_and_absolute_that_disagree_are_unclear() -> None:
    assert extract_delay("открой почту через 10 минут в 18 часов", "ru", now=_NOW) == UnclearDelay(
        marker="через 10 минут в 18 часов", remainder="открой почту"
    )


def test_extract_delay_zero_count_is_rejected() -> None:
    assert extract_delay("сделай через 0 минут", "ru", now=_NOW) is None


def test_extract_delay_uses_wall_clock_when_now_omitted(monkeypatch: pytest.MonkeyPatch) -> None:
    import modules.delayed_execution.command_parser as parser_module

    class _FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz: Any = None) -> _FrozenDatetime:
            return cls(2026, 1, 1, 8, 0, 0)

    monkeypatch.setattr(parser_module, "datetime", _FrozenDatetime)

    spec = extract_delay("открой браузер через 10 минут", "ru")

    assert spec is not None
    assert spec.run_at == datetime(2026, 1, 1, 8, 10, 0)


def test_extract_delay_english_at_number_percent_is_not_a_clock_time() -> None:
    assert extract_delay("set the volume at 20 percent", "en", now=_NOW) is None


@pytest.mark.parametrize(
    ("text", "hour", "minute", "remainder"),
    [
        ("turn off the computer at 18", 18, 0, "turn off the computer"),
        ("turn off the computer at 18:30", 18, 30, "turn off the computer"),
        ("open the browser at 9 o'clock", 9, 0, "open the browser"),
        ("open the browser at 21.15", 21, 15, "open the browser"),
    ],
)
def test_extract_delay_english_clock_time_forms(text: str, hour: int, minute: int, remainder: str) -> None:
    spec = extract_delay(text, "en", now=_NOW)

    assert spec is not None
    assert (spec.run_at.hour, spec.run_at.minute) == (hour, minute)
    assert spec.remainder == remainder


def test_is_due_boundaries() -> None:
    task = DelayedCommand(command_name="act", command_params={}, run_at=_NOW, original_text="x")

    assert task.is_due(_NOW) is True
    assert task.is_due(_NOW - timedelta(microseconds=1)) is False
    task.status = DelayedCommandStatus.CANCELLED
    assert task.is_due(_NOW + timedelta(days=1)) is False


def test_run_due_respects_injected_now(uow_factory: Callable[[], DelayedExecutionUnitOfWork]) -> None:
    dispatcher, fired = _recording_dispatcher()
    _schedule(uow_factory, "act", _NOW + timedelta(minutes=5))

    before = asyncio.run(service_layer.run_due(uow_factory(), dispatcher, now=_NOW))
    after = asyncio.run(service_layer.run_due(uow_factory(), dispatcher, now=_NOW + timedelta(minutes=5)))
    again = asyncio.run(service_layer.run_due(uow_factory(), dispatcher, now=_NOW + timedelta(hours=1)))

    assert (before, after, again) == (0, 1, 0)
    assert len(fired) == 1


def test_cancelled_task_never_fires(uow_factory: Callable[[], DelayedExecutionUnitOfWork]) -> None:
    dispatcher, fired = _recording_dispatcher()
    task_id = _schedule(uow_factory, "act", _NOW)
    service_layer.cancel(uow_factory(), task_id)

    handled = asyncio.run(service_layer.run_due(uow_factory(), dispatcher, now=_NOW + timedelta(hours=1)))

    assert handled == 0
    assert fired == []


def test_dangerous_without_preconfirmation_is_not_run_and_counts_as_failed(
    uow_factory: Callable[[], DelayedExecutionUnitOfWork],
) -> None:
    dispatcher, fired = _recording_dispatcher(dangerous=True)
    task_id = _schedule(uow_factory, "act", _NOW, pre_confirmed=False)

    asyncio.run(service_layer.run_due(uow_factory(), dispatcher, now=_NOW))

    assert fired == []
    with uow_factory() as uow:
        task = uow.commands.get(task_id)
    assert task is not None and task.status is DelayedCommandStatus.FAILED


def test_unknown_command_marks_failed_and_others_still_fire(
    uow_factory: Callable[[], DelayedExecutionUnitOfWork],
) -> None:
    dispatcher, fired = _recording_dispatcher()
    missing_id = _schedule(uow_factory, "no_such_command", _NOW)
    ok_id = _schedule(uow_factory, "act", _NOW)

    handled = asyncio.run(service_layer.run_due(uow_factory(), dispatcher, now=_NOW))

    assert handled == 2
    assert len(fired) == 1
    with uow_factory() as uow:
        assert uow.commands.get(missing_id).status is DelayedCommandStatus.FAILED
        assert uow.commands.get(ok_id).status is DelayedCommandStatus.DONE


async def test_delayed_list_empty(patched_handlers: Callable[[], DelayedExecutionUnitOfWork]) -> None:
    result = await handlers_module._handle_delayed_list({})

    assert result == {"tasks": [], "message": "Отложенных задач нет."}


async def test_delayed_list_describes_pending_in_run_order(
    patched_handlers: Callable[[], DelayedExecutionUnitOfWork],
) -> None:
    later = _schedule(patched_handlers, "act", datetime(2026, 8, 30, 18, 5), "выключи свет в 18:05")
    sooner = _schedule(patched_handlers, "act", datetime(2026, 8, 30, 13, 0), "открой почту через час")

    result = await handlers_module._handle_delayed_list({})

    assert [task["id"] for task in result["tasks"]] == [sooner, later]
    assert result["tasks"][0]["run_at"] == "2026-08-30T13:00:00"
    assert result["message"] == (
        f"Отложенные задачи: №{sooner}: открой почту через час — 30.08.2026 в 13:00; "
        f"№{later}: выключи свет в 18:05 — 30.08.2026 в 18:05."
    )


async def test_delayed_cancel_success(patched_handlers: Callable[[], DelayedExecutionUnitOfWork]) -> None:
    task_id = _schedule(patched_handlers, "act", _NOW + timedelta(hours=1))

    result = await handlers_module._handle_delayed_cancel({"task_id": str(task_id)})

    assert result == {"task_id": task_id, "cancelled": True, "message": f"Отложенная задача №{task_id} отменена."}
    assert service_layer.list_pending(patched_handlers()) == []


async def test_delayed_cancel_unknown_or_repeated_raises(
    patched_handlers: Callable[[], DelayedExecutionUnitOfWork],
) -> None:
    task_id = _schedule(patched_handlers, "act", _NOW + timedelta(hours=1))
    await handlers_module._handle_delayed_cancel({"task_id": task_id})

    with pytest.raises(RuntimeError, match="не найдена или уже выполнена"):
        await handlers_module._handle_delayed_cancel({"task_id": task_id})
    with pytest.raises(RuntimeError, match="№999"):
        await handlers_module._handle_delayed_cancel({"task_id": 999})


async def test_delayed_cancel_without_id_raises(patched_handlers: Callable[[], DelayedExecutionUnitOfWork]) -> None:
    with pytest.raises(ValueError, match="Не указан номер"):
        await handlers_module._handle_delayed_cancel({})


async def test_delayed_cancel_non_numeric_id_is_failed_response(
    patched_handlers: Callable[[], DelayedExecutionUnitOfWork],
) -> None:
    dispatcher = CommandDispatcher()
    handlers_module.register_commands(dispatcher)

    response = await dispatcher.dispatch("delayed_cancel", {"task_id": "abc"})

    assert response.status == CommandStatus.FAILED


def test_register_commands_are_not_dangerous() -> None:
    dispatcher = CommandDispatcher()
    handlers_module.register_commands(dispatcher)

    commands = {c.name: c for c in dispatcher.list_commands()}

    assert commands["delayed_list"].dangerous is False
    assert commands["delayed_cancel"].dangerous is False


def test_tick_swallows_storage_errors() -> None:
    def _broken_factory() -> DelayedExecutionUnitOfWork:
        raise OSError("disk gone")

    runner = DelayedCommandRunner(
        CommandDispatcher(), interval_seconds=999, uow_factory=_broken_factory, bus=MessageBus()
    )

    runner.run_once()

    assert runner.last_error == "OSError"


def test_runner_thread_fires_due_command_then_stops(
    uow_factory: Callable[[], DelayedExecutionUnitOfWork],
) -> None:
    fired = threading.Event()

    async def _handler(_params: dict[str, Any]) -> dict[str, Any]:
        fired.set()
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("act", _handler, dangerous=False, description="")
    _schedule(uow_factory, "act", datetime.now() - timedelta(seconds=1))
    runner = DelayedCommandRunner(dispatcher, interval_seconds=999, uow_factory=uow_factory, bus=MessageBus())

    runner.start()
    try:
        assert runner.is_running is True
        assert fired.wait(timeout=5) is True
    finally:
        runner.stop()

    assert runner.is_running is False
    assert service_layer.list_pending(uow_factory()) == []


def test_runner_start_is_idempotent_and_stop_without_start_is_safe(
    uow_factory: Callable[[], DelayedExecutionUnitOfWork],
) -> None:
    runner = DelayedCommandRunner(CommandDispatcher(), interval_seconds=999, uow_factory=uow_factory, bus=MessageBus())
    runner.stop()

    runner.start()
    first_thread = runner._thread
    runner.start()
    try:
        assert runner._thread is first_thread
    finally:
        runner.stop()

    assert runner._thread is None


def test_runner_loop_waits_interval_between_ticks(monkeypatch: pytest.MonkeyPatch) -> None:
    runner = DelayedCommandRunner(CommandDispatcher(), interval_seconds=7)
    ticks: list[int] = []
    waits: list[float] = []

    def _tick() -> None:
        ticks.append(1)

    def _wait(timeout: float) -> bool:
        waits.append(timeout)
        if len(waits) >= 3:
            runner._stop_event.set()
        return runner._stop_event.is_set()

    monkeypatch.setattr(runner, "_tick", _tick)
    monkeypatch.setattr(runner._stop_event, "wait", _wait)

    runner._run()

    assert len(ticks) == 3
    assert waits == [7, 7, 7]
