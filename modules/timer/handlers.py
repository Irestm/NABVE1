from __future__ import annotations

from datetime import timedelta
from typing import Any

from core.dispatcher import CommandDispatcher
from core.i18n import t
from modules.timer import messages as msg
from modules.timer import service_layer


def _format_duration(duration: timedelta) -> str:
    total_seconds = max(0, int(duration.total_seconds()))
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    parts: list[str] = []
    if hours:
        parts.append(t(msg.HOURS, count=hours))
    if minutes:
        parts.append(t(msg.MINUTES, count=minutes))
    if seconds or not parts:
        parts.append(t(msg.SECONDS, count=seconds))
    return " ".join(parts)


async def _handle_toggle_timer(params: dict[str, Any]) -> dict[str, Any]:
    minutes = params.get("minutes")
    if minutes is not None:
        minutes = float(minutes)
        if minutes <= 0:
            raise ValueError("Продолжительность таймера должна быть больше нуля.")
        label = (params.get("label") or "").strip() or t(msg.DEFAULT_LABEL)
        timer_id = service_layer.start_timer(minutes * 60, label)
        return {
            "timer_id": timer_id,
            "running": True,
            "message": t(msg.STARTED, label=label, duration=_format_duration(timedelta(minutes=minutes))),
        }

    timer_id_raw = params.get("timer_id")
    if timer_id_raw is not None:
        cancelled = service_layer.cancel_timer(int(timer_id_raw))
        message = t(msg.CANCELLED if cancelled else msg.NOT_FOUND)
        return {"cancelled_count": int(cancelled), "running": False, "message": message}

    active = service_layer.list_active_timers()
    for timer in active:
        service_layer.cancel_timer(int(timer["id"]))
    message = t(msg.CANCELLED_COUNT, count=len(active)) if active else t(msg.NONE_ACTIVE)
    return {"cancelled_count": len(active), "running": False, "message": message}


async def _handle_list_active_timers(_params: dict[str, Any]) -> dict[str, Any]:
    active = service_layer.list_active_timers()
    if not active:
        message = t(msg.NONE_ACTIVE)
    else:
        listed = "; ".join(
            t(
                msg.REMAINING,
                label=timer["label"],
                duration=_format_duration(timedelta(seconds=timer["remaining_seconds"])),
            )
            for timer in active
        )
        message = t(msg.ACTIVE, timers=listed)
    return {"timers": active, "message": message}


async def _handle_toggle_stopwatch(_params: dict[str, Any]) -> dict[str, Any]:
    if service_layer.stopwatch_elapsed() is None:
        service_layer.start_stopwatch()
        return {"running": True, "message": t(msg.STOPWATCH_STARTED)}

    elapsed = service_layer.stop_stopwatch()
    return {
        "running": False,
        "elapsed_seconds": elapsed.total_seconds(),
        "message": t(msg.STOPWATCH_RESULT, duration=_format_duration(elapsed)),
    }


def register_commands(dispatcher: CommandDispatcher) -> None:
    dispatcher.register(
        "toggle_timer",
        _handle_toggle_timer,
        dangerous=False,
        description=(
            "Если указаны minutes — поставить таймер на это число минут (опционально label), сообщит, когда "
            "время выйдет. Если minutes не указаны — отменить таймер по timer_id, или все активные таймеры, "
            "если timer_id тоже не указан."
        ),
    )
    dispatcher.register(
        "list_active_timers",
        _handle_list_active_timers,
        dangerous=False,
        description="Показать все активные таймеры и сколько времени у каждого осталось.",
    )
    dispatcher.register(
        "toggle_stopwatch",
        _handle_toggle_stopwatch,
        dangerous=False,
        description="Запустить секундомер, если он выключен, или остановить и показать прошедшее время, если включён.",
    )
