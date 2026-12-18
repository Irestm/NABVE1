from __future__ import annotations

from core.models import AssistantState, CommandStatus
from core.state import state_manager
from core.voice import confirmation_phrase
from core.voice import messages as msg
from core.voice.command_chain import one_command
from core.voice.flows import free_text, messaging
from core.voice.flows.registry import COMMAND_FLOWS, UTTERANCE_CLAIMS
from core.voice.flows.scheduling import save_heard_reminder, schedule_delayed_command
from core.voice.flows.turn import FlowResult, VoiceTurn
from core.voice.intent import Command, interpret
from core.voice.interruption import TurnCancelled
from core.voice.plugin_match import match_plugin_command
from modules import multi_command_parser
from modules.custom_commands import dispatcher as custom_commands
from modules.custom_commands.domain import ActionType, CustomCommand
from modules.delayed_execution import command_parser as delayed_command_parser
from modules.hardware_adaptive import command_classifier
from modules.task_orchestrator.step_names import lacks_value, step_name

_NEEDS_PENDING_MESSAGE = ("messaging_reply", "messaging_snooze")


def run(text: str, turn: VoiceTurn) -> bool:
    """Handles one transcribed utterance: a delayed command, several chained
    ones ("X и Y") or a single one. Returns True if the stop word
    interrupted it. The assistant is IDLE again when this returns."""
    heard = save_heard_reminder(text, turn)
    if heard is not None:
        state_manager.set_state(AssistantState.IDLE)
        return heard

    delay = delayed_command_parser.extract_delay(text, turn.spoken_language)
    if delay is not None:
        interrupted = schedule_delayed_command(delay, text, turn)
        if interrupted is not None:
            state_manager.set_state(AssistantState.IDLE)
            return interrupted

    parts = multi_command_parser.split_commands(text, turn.spoken_language)
    if (
        len(parts) > 1
        and custom_commands.match(text) is None
        and not one_command(text, parts, turn.spoken_language, interpret)
    ):
        return any(_run_one(part, turn, part_of_multi=True) for part in parts)
    return _run_one(text, turn, part_of_multi=False)


def _run_one(text: str, turn: VoiceTurn, *, part_of_multi: bool) -> bool:
    """A stop word that cancels any awaited step, from recognising the
    command to running it, interrupts the turn like one heard during a
    reply."""
    try:
        interrupted = _resolve_and_execute(text, turn, part_of_multi=part_of_multi)
    except TurnCancelled:
        interrupted = True
    state_manager.set_state(AssistantState.IDLE)
    return interrupted


def _needs_confirmation(custom: CustomCommand) -> bool:
    """The setting is read on every call rather than stored as a dangerous
    flag on the dispatcher command: it can be toggled without re-registering
    any custom command (see modules/custom_commands/dispatcher.py)."""
    return (
        custom.action_type in (ActionType.LAUNCH_APP, ActionType.TEXT_INSTRUCTION)
        and custom_commands.requires_confirmation()
    )


def _resolve_and_execute(text: str, turn: VoiceTurn, *, part_of_multi: bool) -> bool:
    custom = custom_commands.match(text)
    if custom is not None and _needs_confirmation(custom):
        approved = turn.ask_yes_no(
            turn.text(msg.RUN_CUSTOM_COMMAND, phrase=custom.trigger_phrase), turn.response_language
        )
        if approved is None:
            return True
        if not approved:
            turn.say(turn.text(msg.NOT_RUNNING))
            return False

    command: Command | None
    if custom is not None and custom.action_type is not ActionType.TEXT_INSTRUCTION:
        command = Command(name=custom_commands.dispatcher_command_name(custom.id), params={})
        instruction = text
    else:
        instruction = text if custom is None else custom.action_payload.get("instruction", "")
        command, interrupted = _interpret(instruction, turn)
        if command is None:
            if part_of_multi and not interrupted:
                return turn.say(turn.text(msg.PART_NOT_UNDERSTOOD, text=text))
            return interrupted

    turn.dialog.last_exchange = (
        f"Пользователь сказал: «{instruction}». Ассистент выполнил команду "
        f"{command.name} с параметрами {command.params}."
    )
    if confirmation_phrase.is_enabled() and turn.say(confirmation_phrase.get_confirmation_phrase()):
        return True
    return _execute(command, turn)


def _interpret(text: str, turn: VoiceTurn) -> FlowResult:
    """Cheapest and most specific first: active modes, rule-based phrases,
    plugins, the local classifier, and only then the AI."""
    for claim in UTTERANCE_CLAIMS:
        command = claim(text, turn)
        if command is not None:
            return command, False

    command = interpret(text, turn.spoken_language)
    if command is not None and command.name in _NEEDS_PENDING_MESSAGE and not messaging.has_pending_messages():
        command = None
    if command is None:
        command = match_plugin_command(text)
    if command is None:
        command = command_classifier.match_system_command(text)
    if command is not None:
        return command, False
    command, interrupted = free_text.ask(text, turn)
    if command is None or not command.guessed:
        return command, interrupted
    return _confirm_guess(command, turn)


def _confirm_guess(command: Command, turn: VoiceTurn) -> FlowResult:
    """A dangerous command without a flow of its own is asked about by the
    dispatcher, so it is not asked about twice."""
    if lacks_value(command.name, command.params):
        return None, turn.say_not_understood()
    if turn.dispatcher.is_dangerous(command.name) and command.name not in COMMAND_FLOWS:
        return command, False
    action = step_name(command.name, command.params, turn.response_language)
    approved = turn.ask_yes_no(turn.text(msg.DID_YOU_MEAN_COMMAND, action=action), turn.spoken_language)
    if approved is None:
        return None, True
    if not approved:
        return None, turn.say(turn.text(msg.NOT_RUNNING))
    return command, False


def _execute(command: Command, turn: VoiceTurn) -> bool:
    flow = COMMAND_FLOWS.get(command.name)
    if flow is not None:
        resolved, interrupted = flow(command, turn)
        if resolved is None:
            return interrupted
        command = resolved

    response = turn.run(turn.dispatcher.dispatch(command.name, command.params))
    if response.status == CommandStatus.CONFIRMATION_REQUIRED and response.token:
        turn.say_response(response)
        approved = turn.listen_yes_no(turn.spoken_language)
        response = turn.run(turn.dispatcher.confirm(response.token, approved))
    return turn.say_response(response)
