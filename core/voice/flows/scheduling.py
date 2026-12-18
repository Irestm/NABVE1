from __future__ import annotations

from core.voice import messages as msg
from core.voice.flows import launching
from core.voice.flows.turn import FlowResult, VoiceTurn
from core.voice.intent import Command
from modules.calendar import extraction
from modules.delayed_execution import messages as delayed_msg
from modules.delayed_execution import resolver as delayed_resolver
from modules.delayed_execution import service_layer as delayed_service_layer
from modules.delayed_execution.command_parser import DelaySpec, UnclearDelay
from modules.delayed_execution.heard_reminder import extract_heard_reminder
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


def save_heard_reminder(text: str, turn: VoiceTurn) -> bool | None:
    """Saves a reminder whose words had to be repaired, after a "yes". None
    when the utterance is not one; True on a stop-word barge-in."""
    heard = extract_heard_reminder(text, turn.spoken_language)
    if heard is None:
        return None
    planned = delayed_resolver.plan(heard, turn.spoken_language, turn.dispatcher)
    if not isinstance(planned, delayed_resolver.RunNow):
        return None
    command = planned.command
    question = turn.text(
        delayed_msg.CONFIRM_HEARD_REMINDER,
        when=delayed_msg.when_text(heard, turn.response_language),
        title=command.params["title"],
    )
    approved = turn.ask_yes_no(question, turn.spoken_language)
    if approved is None:
        return True
    if not approved:
        return turn.say(turn.text(delayed_msg.NOT_REMINDING))
    return turn.say_response(turn.run(turn.dispatcher.dispatch(command.name, command.params)))


def schedule_delayed_command(delay: DelaySpec | UnclearDelay, original_text: str, turn: VoiceTurn) -> bool | None:
    """Stores the non-time part of the utterance to run at delay.run_at. A
    dangerous command is confirmed right here: there is nobody to ask when
    the timer elapses. Returns True on a stop-word barge-in, None when the
    time words turned out to belong to the command itself."""
    if isinstance(delay, UnclearDelay):
        return turn.say(turn.text(delayed_msg.UNCLEAR_TIME, marker=delay.marker))

    planned = delayed_resolver.plan(delay, turn.spoken_language, turn.dispatcher)
    if isinstance(planned, delayed_resolver.NotDelayed):
        return None
    if isinstance(planned, delayed_resolver.Refused):
        return turn.say(turn.text(planned.message, command=delay.remainder))
    if isinstance(planned, delayed_resolver.RunNow):
        return turn.say_response(turn.run(turn.dispatcher.dispatch(planned.command.name, planned.command.params)))

    command = planned.command
    if command.name == "open_app":
        resolved, interrupted = launching.open_app(command, turn)
        if resolved is None:
            return interrupted
        command = resolved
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
