from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

from core.dispatcher import CommandDispatcher
from core.i18n import t
from modules.delayed_execution import messages as msg
from modules.delayed_execution import service_layer
from modules.delayed_execution.uow import DelayedExecutionUnitOfWork


def _describe(task) -> str:
    time = task.run_at.strftime("%H:%M")
    if task.run_at.date() == datetime.now().date():
        return t(msg.TASK_LINE, number=task.id, text=task.original_text, time=time)
    date = task.run_at.strftime("%d.%m.%Y")
    return t(msg.TASK_LINE_DATED, number=task.id, text=task.original_text, date=date, time=time)


async def _handle_delayed_list(_params: dict[str, Any]) -> dict[str, Any]:
    tasks = await asyncio.to_thread(service_layer.list_pending, DelayedExecutionUnitOfWork())
    if not tasks:
        return {"tasks": [], "message": t(msg.NO_TASKS)}
    listed = "; ".join(_describe(task) for task in tasks)
    return {
        "tasks": [
            {
                "id": task.id,
                "original_text": task.original_text,
                "command_name": task.command_name,
                "run_at": task.run_at.isoformat(),
            }
            for task in tasks
        ],
        "message": t(msg.TASKS, tasks=listed),
    }


async def _handle_delayed_cancel(params: dict[str, Any]) -> dict[str, Any]:
    task_id = params.get("task_id")
    if task_id is None:
        raise ValueError("Не указан номер отложенной задачи.")
    cancelled = await asyncio.to_thread(service_layer.cancel, DelayedExecutionUnitOfWork(), int(task_id))
    if not cancelled:
        raise RuntimeError(f"Отложенная задача №{task_id} не найдена или уже выполнена.")
    return {"task_id": int(task_id), "cancelled": True, "message": t(msg.TASK_CANCELLED, number=task_id)}


def register_commands(dispatcher: CommandDispatcher) -> None:
    dispatcher.register(
        "delayed_list",
        _handle_delayed_list,
        dangerous=False,
        description="Показать отложенные (запланированные на потом) команды.",
    )
    dispatcher.register(
        "delayed_cancel",
        _handle_delayed_cancel,
        dangerous=False,
        description="Отменить отложенную команду по её номеру (task_id).",
    )
