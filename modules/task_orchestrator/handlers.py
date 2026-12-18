from __future__ import annotations

from typing import Any

from core.dispatcher import CommandDispatcher
from core.i18n import t
from core.logger import get_logger
from core.models import CommandStatus
from modules.task_orchestrator import messages as msg

logger = get_logger(__name__)

RUN_TASK_PLAN = "run_task_plan"
AWAITING_CONFIRMATION_KEY = "awaiting_confirmation"


def register_commands(dispatcher: CommandDispatcher) -> None:
    async def _handle_run_task_plan(params: dict[str, Any]) -> dict[str, Any]:
        """Executes an already-built, already-announced TaskPlan step by
        step through this same dispatcher. The announcement covers only the
        safe steps: a step the dispatcher marks dangerous (shutdown,
        delete_folder) is never auto-confirmed, because a summary of the
        goal is not a "yes" to that particular action. The plan stops right
        before it and reports its index in `awaiting_confirmation`; the voice
        flow, or confirmation.py for typed chats, asks about that step by
        name and resumes with the rest.

        Stops at the first step that doesn't reach EXECUTED rather than
        continuing blindly through the rest of the plan: a later step often
        depends on an earlier one having actually succeeded."""
        steps = params.get("steps")
        if not steps or not isinstance(steps, list):
            raise ValueError("Не указаны шаги плана.")

        results: list[dict[str, Any]] = []
        for index, step in enumerate(steps):
            command = step.get("command")
            step_params = step.get("params") or {}

            if dispatcher.is_dangerous(command):
                logger.info("Task plan stopped before dangerous step '%s' awaiting confirmation", command)
                return {
                    "steps": results,
                    AWAITING_CONFIRMATION_KEY: index,
                    "message": t(msg.STEP_NEEDS_CONFIRMATION, command=command),
                }

            response = await dispatcher.dispatch(command, step_params)

            results.append({"command": command, "status": response.status.value, "message": response.message})
            if response.status != CommandStatus.EXECUTED:
                logger.warning(
                    "Task plan step '%s' did not execute (status=%s); stopping plan",
                    command,
                    response.status,
                )
                return {"steps": results, "message": t(msg.PARTLY_DONE, reason=response.message)}

        return {"steps": results, "message": params.get("announcement") or t(msg.ALL_DONE)}

    dispatcher.register(
        RUN_TASK_PLAN,
        _handle_run_task_plan,
        dangerous=True,
        description=(
            "Разбить составную, многошаговую голосовую команду (raw_text) на последовательность "
            "других команд системы и выполнить их по порядку — например, «открой калькулятор и "
            "покажи список окон». Использовать только когда запрос явно называет два и более "
            "отдельных действия подряд; для одного действия — своя отдельная команда."
        ),
    )
