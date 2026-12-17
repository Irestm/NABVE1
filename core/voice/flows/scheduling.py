from __future__ import annotations

from core.voice import messages as msg
from core.voice.flows.turn import FlowResult, VoiceTurn
from core.voice.intent import Command
from modules.calendar import extraction
from modules.delayed_execution import messages as delayed_msg
from modules.delayed_execution import resolver as delayed_resolver
from modules.delayed_execution import service_layer as delayed_service_layer
from modules.delayed_execution.command_parser import DelaySpec
from modules.delayed_execution.uow import DelayedExecutionUnitOfWork


def schedule_event(command: Command, turn: VoiceTurn) -> FlowResult:
    """ "schedule_event": turns free text ("в пятницу", "через час") into a
    structured event with AI, asking for details if none were given, and
    rewrites the command into a plain "calendar_create_event" — the calendar
    module never needs to know about this voice shortcut. Gives up if
    nothing usable came back: an event needs a real title and time."""
    raw_text: str | None = command.params.get("raw_text", "").strip()
    if not raw_text:
        raw_text = turn.ask_free_text(turn.text(msg.WHAT_AND_WHEN), detail="Жду детали")
        if raw_text is None:
            return None, True
        if not raw_text:
            return None, False

    event = turn.run_or_none(extraction.extract_event(raw_text), "Event extraction failed; giving up on this request")
    if event is None:
        return None, turn.say_not_understood()

    params = {
        "title": event.title,
        "event_time": event.event_time.isoformat(),
        "remind_before_minutes": str(event.remind_before_minutes),
        "recurrence": event.recurrence.value,
        "category": event.category,
        "critical": event.critical,
    }
    return Command(name="calendar_create_event", params=params), False


def schedule_delayed_command(delay: DelaySpec, original_text: str, turn: VoiceTurn) -> bool:
    """Stores the non-time part of the utterance to run at delay.run_at. A
    dangerous command is confirmed right here: there is nobody to ask when
    the timer elapses. Returns True on a stop-word barge-in."""
    command = delayed_resolver.resolve_command(delay.remainder, turn.spoken_language)
    if command is None:
        return turn.say(turn.text(delayed_msg.NOT_UNDERSTOOD, command=delay.remainder))

    dangerous = turn.dispatcher.is_dangerous(command.name)
    if dangerous:
        approved = turn.ask_yes_no(
            turn.text(
                delayed_msg.CONFIRM_DANGEROUS,
                command=delay.remainder,
                when=delayed_msg.postpone_text(delay, turn.response_language),
            ),
            turn.spoken_language,
        )
        if approved is None:
            return True
        if not approved:
            return turn.say(turn.text(delayed_msg.NOT_POSTPONING))

    delayed_service_layer.schedule(DelayedExecutionUnitOfWork(), command, delay.run_at, original_text, dangerous)
    when = delayed_msg.when_text(delay, turn.response_language)
    return turn.say(turn.text(delayed_msg.SCHEDULED, command=delay.remainder, when=when))
