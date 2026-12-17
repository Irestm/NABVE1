from __future__ import annotations

from core.models import CommandResponse
from core.voice.flows.turn import FlowResult, VoiceTurn
from core.voice.intent import Command
from modules.task_orchestrator import announce as task_orchestrator_announce
from modules.task_orchestrator import service_layer as task_orchestrator_service_layer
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
    perform_ui_action, announces it before running it. The executor in
    modules/task_orchestrator/handlers.py confirms each step itself, since
    the whole plan has already been announced."""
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

    params = {
        "steps": [{"command": step.command, "params": step.params} for step in plan.steps],
        "announcement": announcement,
    }
    return None, turn.say_response(turn.dispatch_announced(command.name, params))
