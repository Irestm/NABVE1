from __future__ import annotations

from typing import Any

from core.dispatcher import CommandDispatcher
from core.i18n import language_scope, t
from core.models import CommandResponse, CommandStatus
from modules.task_orchestrator import messages as msg
from modules.task_orchestrator.announce import step_confirmation_question
from modules.task_orchestrator.handlers import AWAITING_CONFIRMATION_KEY, RUN_TASK_PLAN
from modules.task_orchestrator.step_names import step_name


def request_plan(
    dispatcher: CommandDispatcher, steps: list[dict[str, Any]], goal: str, announcement: str, language: str
) -> CommandResponse:
    """Asks about the plan, then about each dangerous step in turn, through
    the dispatcher's own confirmation tokens: typed and phone chats have no
    open conversation to ask in, so every "yes" is a separate request."""

    async def run(response: CommandResponse) -> CommandResponse:
        return _ask_about_next(dispatcher, response, steps, language)

    return dispatcher.request_confirmation(
        RUN_TASK_PLAN,
        {"steps": steps, "announcement": announcement},
        t(
            msg.CONFIRM_PLAN,
            language,
            goal=goal,
            steps=" → ".join(step_name(step["command"], step.get("params") or {}, language) for step in steps),
        ),
        then=run,
    )


def _ask_about_next(
    dispatcher: CommandDispatcher, response: CommandResponse, steps: list[dict[str, Any]], language: str
) -> CommandResponse:
    index = (response.result or {}).get(AWAITING_CONFIRMATION_KEY)
    if response.status != CommandStatus.EXECUTED or not isinstance(index, int):
        return response
    step = steps[index]
    rest = steps[index + 1 :]

    async def resume(step_response: CommandResponse) -> CommandResponse:
        if step_response.status != CommandStatus.EXECUTED or not rest:
            return step_response
        with language_scope(language):
            resumed = await dispatcher.dispatch_preconfirmed(RUN_TASK_PLAN, {"steps": rest})
        return _ask_about_next(dispatcher, resumed, rest, language)

    step_params = step.get("params") or {}
    return dispatcher.request_confirmation(
        step["command"],
        step_params,
        step_confirmation_question(step["command"], step_params, language),
        then=resume,
        declined=t(msg.STEP_DECLINED, language),
    )
