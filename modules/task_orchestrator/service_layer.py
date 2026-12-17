from __future__ import annotations

from core.dispatcher import CommandDispatcher
from modules.task_orchestrator import planner
from modules.task_orchestrator.domain import TaskPlan

ORCHESTRATOR_COMMAND_NAME = "run_task_plan"


async def build_plan(goal_text: str, dispatcher: CommandDispatcher) -> TaskPlan | None:
    """Asks the planner to turn a free-text composite instruction into a
    TaskPlan of real dispatcher commands — see
    modules.task_orchestrator.planner.plan for the actual model call and
    per-step validation. Called from
    core/voice/flows/screen_actions.py::perform_task_plan before anything is spoken
    or executed."""
    commands = [c for c in dispatcher.list_commands() if c.name != ORCHESTRATOR_COMMAND_NAME]
    return await planner.plan(goal_text, commands)
