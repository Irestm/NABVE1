from __future__ import annotations

from modules.task_orchestrator.domain import TaskPlan

_TEMPLATE = {
    "ru": "Выполняю составную задачу из {count} шагов: {goal}.",
    "uk": "Виконую складену задачу з {count} кроків: {goal}.",
    "en": "Running a {count}-step task: {goal}.",
}


def describe_plan(plan: TaskPlan, language: str) -> str:
    template = _TEMPLATE.get(language, _TEMPLATE["ru"])
    return template.format(count=len(plan.steps), goal=plan.goal_text)
