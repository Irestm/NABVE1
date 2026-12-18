from __future__ import annotations

import asyncio
import concurrent.futures
import threading
from collections.abc import Coroutine
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TypedDict

from core.i18n import announcement_language, t
from core.logger import get_logger
from core.message_bus import MessageBus, message_bus
from modules.timer import messages as msg
from modules.timer.events import TimerFired

logger = get_logger(__name__)


@dataclass
class _ActiveTimer:
    label: str
    task: asyncio.Task[None] | concurrent.futures.Future[None]
    ends_at: datetime


class ActiveTimerInfo(TypedDict):
    id: int
    label: str
    remaining_seconds: int


_active_timers: dict[int, _ActiveTimer] = {}
_next_timer_id = 1
_app_loop: asyncio.AbstractEventLoop | None = None
_registry_lock = threading.Lock()

_stopwatch_started_at: datetime | None = None


def bind_loop(loop: asyncio.AbstractEventLoop | None) -> None:
    """Called at backend startup with the server loop. A voice turn runs in
    its own asyncio.run, which cancels every task left when the turn ends,
    so a countdown has to live on a loop that outlives the turn."""
    global _app_loop
    _app_loop = loop


def _schedule(coroutine: Coroutine[None, None, None]) -> asyncio.Task[None] | concurrent.futures.Future[None]:
    loop = _app_loop
    if loop is None or loop.is_closed() or not loop.is_running():
        return asyncio.get_running_loop().create_task(coroutine)
    try:
        running = asyncio.get_running_loop()
    except RuntimeError:
        running = None
    if running is loop:
        return loop.create_task(coroutine)
    return asyncio.run_coroutine_threadsafe(coroutine, loop)


def _allocate_timer_id() -> int:
    global _next_timer_id
    value = _next_timer_id
    _next_timer_id += 1
    return value


async def _run_timer(timer_id: int, seconds: float, label: str, bus: MessageBus) -> None:
    try:
        await asyncio.sleep(seconds)
    except asyncio.CancelledError:
        return
    finally:
        with _registry_lock:
            _active_timers.pop(timer_id, None)
    await bus.publish(
        TimerFired(timer_id=timer_id, label=label, message=t(msg.TIMER_FIRED, announcement_language(), label=label))
    )


def start_timer(seconds: float, label: str, bus: MessageBus = message_bus, now: datetime | None = None) -> int:
    ends_at = (now or datetime.now()) + timedelta(seconds=seconds)
    with _registry_lock:
        timer_id = _allocate_timer_id()
        task = _schedule(_run_timer(timer_id, seconds, label, bus))
        _active_timers[timer_id] = _ActiveTimer(label=label, task=task, ends_at=ends_at)
    return timer_id


def cancel_timer(timer_id: int) -> bool:
    with _registry_lock:
        active = _active_timers.pop(timer_id, None)
    if active is None:
        return False
    active.task.cancel()
    return True


def list_active_timers(now: datetime | None = None) -> list[ActiveTimerInfo]:
    reference = now or datetime.now()
    return [
        {
            "id": timer_id,
            "label": active.label,
            "remaining_seconds": max(0, int((active.ends_at - reference).total_seconds())),
        }
        for timer_id, active in list(_active_timers.items())
    ]


def start_stopwatch(now: datetime | None = None) -> None:
    global _stopwatch_started_at
    _stopwatch_started_at = now or datetime.now()


def stop_stopwatch(now: datetime | None = None) -> timedelta:
    global _stopwatch_started_at
    if _stopwatch_started_at is None:
        raise RuntimeError("Секундомер сначала нужно запустить.")
    elapsed = (now or datetime.now()) - _stopwatch_started_at
    _stopwatch_started_at = None
    return elapsed


def stopwatch_elapsed(now: datetime | None = None) -> timedelta | None:
    if _stopwatch_started_at is None:
        return None
    return (now or datetime.now()) - _stopwatch_started_at
