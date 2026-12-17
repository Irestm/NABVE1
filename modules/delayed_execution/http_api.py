from __future__ import annotations

import asyncio

from fastapi import APIRouter

from core.api.persisted import require_persisted
from core.models import CommandResponse, CommandStatus, DelayedTaskResponse
from modules.delayed_execution import service_layer as delayed_execution_service_layer
from modules.delayed_execution.uow import DelayedExecutionUnitOfWork

router = APIRouter()


@router.get("/api/delayed", response_model=list[DelayedTaskResponse])
async def list_delayed_tasks() -> list[DelayedTaskResponse]:
    """Pending delayed commands ("открой браузер через 10 минут"), soonest
    first — see modules/delayed_execution."""
    tasks = await asyncio.to_thread(delayed_execution_service_layer.list_pending, DelayedExecutionUnitOfWork())
    return [
        DelayedTaskResponse(
            id=require_persisted(task.id, "delayed task id"),
            original_text=task.original_text,
            command_name=task.command_name,
            run_at=task.run_at.isoformat(),
        )
        for task in tasks
    ]


@router.post("/api/delayed/{task_id}/cancel", response_model=CommandResponse)
async def cancel_delayed_task(task_id: int) -> CommandResponse:
    cancelled = await asyncio.to_thread(delayed_execution_service_layer.cancel, DelayedExecutionUnitOfWork(), task_id)
    if not cancelled:
        return CommandResponse(
            status=CommandStatus.FAILED,
            command="delayed_cancel",
            message=f"Отложенная задача №{task_id} не найдена или уже выполнена.",
        )
    return CommandResponse(
        status=CommandStatus.EXECUTED,
        command="delayed_cancel",
        message=f"Отложенная задача №{task_id} отменена.",
    )
