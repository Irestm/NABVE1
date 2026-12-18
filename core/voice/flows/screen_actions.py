from __future__ import annotations

from typing import Any

from core.models import CommandResponse, CommandStatus
from core.voice.flows.turn import FlowResult, VoiceTurn
from core.voice.intent import Command
from modules.task_orchestrator import announce as task_orchestrator_announce
from modules.task_orchestrator import service_layer as task_orchestrator_service_layer
from modules.task_orchestrator.handlers import AWAITING_CONFIRMATION_KEY
from modules.ui_automation import announce as ui_announce
from modules.ui_automation import service_layer as ui_service_layer
from modules.ui_automation.domain import UIStep


def perform_ui_action(command: Command, turn: VoiceTurn) -> FlowResult:
    """ "ui_action": grounds the instruction against the focused application
    and speaks the plan out loud BEFORE acting — no click or keystroke runs
    until the announcement has finished playing. If the announcement is
    interrupted the action is abandoned: the user stopped it before hearing
    what was about to happen.

    The command is registered dangerous=True because a raw /api/command call
    bypasses this scenario, and an unconfirmed click sequence from the LAN
    would be remote control of this machine. Here the announcement is the
    confirmation (see VoiceTurn.dispatch_announced)."""
    raw_text = command.params.get("raw_text", "").strip()
    steps = None
    if raw_text:
        steps = turn.run_or_none(ui_service_layer.ground_instruction(raw_text), "UI action grounding failed")
    if not steps:
        return None, turn.say_not_understood()

    announcement = ui_announce.describe_steps(steps, turn.response_language)
    if turn.say(announcement):
        return None, True
    return None, turn.say_response(dispatch_ui_steps(steps, announcement, turn))


def dispatch_ui_steps(steps: list[UIStep], announcement: str, turn: VoiceTurn) -> CommandResponse:
    """Shared with os_agent.py. The real gate has already been passed by the
    caller: an uninterrupted announcement, or a spoken "yes"."""
    params = {"steps": ui_service_layer.to_command_params(steps), "announcement": announcement}
    return turn.dispatch_announced("ui_action", params)


def perform_task_plan(command: Command, turn: VoiceTurn) -> FlowResult:
    """ "run_task_plan": builds a plan of real dispatcher commands and, like
    perform_ui_action, announces it before running it. The announcement is
    the gate for the safe steps only: before each step the dispatcher marks
    dangerous the plan stops and asks about that action by name, and
    anything but a clear "yes" drops it and the rest of the plan."""
    raw_text = command.params.get("raw_text", "").strip()
    plan = None
    if raw_text:
        plan = turn.run_or_none(
            task_orchestrator_service_layer.build_plan(raw_text, turn.dispatcher), "Task plan building failed"
        )
    if not plan or not plan.steps:
        return None, turn.say_not_understood()

    announcement = task_orchestrator_announce.describe_plan(plan, turn.response_language)
    if turn.say(announcement):
        return None, True

    steps: list[dict[str, Any]] = [{"command": step.command, "params": step.params} for step in plan.steps]
    return None, _run_plan_steps(command.name, steps, announcement, turn)


def _awaiting_step(response: CommandResponse) -> int | None:
    if response.status != CommandStatus.EXECUTED or not isinstance(response.result, dict):
        return None
    index = response.result.get(AWAITING_CONFIRMATION_KEY)
    return index if isinstance(index, int) else None


def _run_plan_steps(command_name: str, steps: list[dict[str, Any]], announcement: str, turn: VoiceTurn) -> bool:
    remaining = steps
    while remaining:
        response = turn.dispatch_announced(command_name, {"steps": remaining, "announcement": announcement})
        index = _awaiting_step(response)
        if index is None:
            return turn.say_response(response)

        step = remaining[index]
        question = task_orchestrator_announce.step_confirmation_question(
            step["command"], step["params"], turn.response_language
        )
        approved = turn.ask_yes_no(question, turn.spoken_language)
        if approved is None:
            return True
        if not approved:
            return turn.say(task_orchestrator_announce.step_declined_text(turn.response_language))

        step_response = turn.dispatch_announced(step["command"], step["params"])
        remaining = remaining[index + 1 :]
        if step_response.status != CommandStatus.EXECUTED or not remaining:
            return turn.say_response(step_response)
    return False
