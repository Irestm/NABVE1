from __future__ import annotations

from typing import Any

from core.confirmation_question import confirmation_question
from core.i18n import t
from modules.task_orchestrator import messages as msg
from modules.task_orchestrator.domain import TaskPlan
from modules.task_orchestrator.step_names import step_name

_TEMPLATE = {
    "ru": "Выполняю составную задачу из {count} шагов: {goal}.",
    "uk": "Виконую складену задачу з {count} кроків: {goal}.",
    "en": "Running a {count}-step task: {goal}.",
}


def describe_plan(plan: TaskPlan, language: str) -> str:
    template = _TEMPLATE.get(language, _TEMPLATE["ru"])
    return template.format(count=len(plan.steps), goal=plan.goal_text)


def step_confirmation_question(command: str, params: dict[str, Any], language: str) -> str:
    return confirmation_question(command, params, language) or t(
        msg.CONFIRM_STEP, language, command=step_name(command, params, language)
    )


def step_declined_text(language: str) -> str:
    return t(msg.STEP_DECLINED, language)
