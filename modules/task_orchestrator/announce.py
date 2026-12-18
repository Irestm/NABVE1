from __future__ import annotations

from core.i18n import t
from core.system_messages import CONFIRMATION_QUESTIONS
from modules.task_orchestrator import messages as msg
from modules.task_orchestrator.domain import TaskPlan

_TEMPLATE = {
    "ru": "Выполняю составную задачу из {count} шагов: {goal}.",
    "uk": "Виконую складену задачу з {count} кроків: {goal}.",
    "en": "Running a {count}-step task: {goal}.",
}


def describe_plan(plan: TaskPlan, language: str) -> str:
    template = _TEMPLATE.get(language, _TEMPLATE["ru"])
    return template.format(count=len(plan.steps), goal=plan.goal_text)


def step_confirmation_question(command: str, language: str) -> str:
    question = CONFIRMATION_QUESTIONS.get(command)
    if question is not None:
        return t(question, language)
    return t(msg.CONFIRM_STEP, language, command=command)


def step_declined_text(language: str) -> str:
    return t(msg.STEP_DECLINED, language)
