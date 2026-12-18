from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

from core.dispatcher import CommandDispatcher
from core.i18n import Message, t
from core.voice.intent import Command, interpret
from core.voice.plugin_match import match_plugin_command
from modules.calendar.domain import RecurrenceRule
from modules.delayed_execution import messages as msg
from modules.delayed_execution.command_parser import DelaySpec
from modules.delayed_execution.spoken_dates import find_dates, is_recurring
from modules.delayed_execution.spoken_numbers import tokenize
from modules.hardware_adaptive import command_classifier
from modules.media import youtube

_UNSCHEDULABLE = frozenset(
    {
        "analyze_active_editor",
        "board_game_apply_move",
        "board_game_resign",
        "edit_pending_message",
        "fitness_activate_context",
        "fitness_utterance",
        "messaging_reply",
        "messaging_snooze",
        "messaging_watch_contact",
        "os_agent_run_task",
        "run_task_plan",
        "start_board_game",
        "start_discussion",
        "start_os_agent",
        "stop_os_agent",
        "ui_action",
    }
)
"""Commands that need follow-up voice turns or an AI step before they can
run — a fire-and-forget timer has no way to carry either out."""

_TIME_AWARE = frozenset(
    {
        "weather_get",
        "calendar_create_event",
        "calendar_list_upcoming",
        "calendar_delete_event",
        "delayed_list",
        "delayed_cancel",
    }
)
"""Commands whose time words are their own parameter ("погода завтра в 7
утра"), not a request to run them later."""

_REMINDER_RE = re.compile(
    r"^\s*(?:напомни(?:те)?|нагадай(?:те)?|remind)(?:\s+(?:мне|мені|me))?"
    r"(?:\s+(?:о|об|про|to|about|(?P<clause>что|що|that)))?(?:\s+(?P<title>.*?))?[\s.!?]*$",
    re.IGNORECASE | re.DOTALL,
)

_LEADING_PREPOSITION_RE = re.compile(r"^\s*(?:о|об|про|что|що|to|about|that)\s+", re.IGNORECASE)


@dataclass(frozen=True)
class Refused:
    """Nothing is scheduled; `message` is said back with the remainder as
    {command}."""

    message: Message


@dataclass(frozen=True)
class RunNow:
    """A reminder: the calendar keeps it and rings at the time itself, so the
    command that creates it runs right away."""

    command: Command


@dataclass(frozen=True)
class Postpone:
    command: Command


@dataclass(frozen=True)
class NotDelayed:
    """The time words belong to the command itself; the caller handles the
    utterance as if no delay had been said."""


DelayedPlan = Refused | RunNow | Postpone | NotDelayed


def resolve_command(remainder: str, language: str) -> Command | None:
    """A loose resemblance is not enough here: nobody is asked about it when
    the timer elapses."""
    command = interpret(remainder, language) or match_plugin_command(remainder)
    if command is not None:
        return command
    matched = command_classifier.match_system_command(remainder)
    return None if matched is not None and matched.guessed else matched


def _names_another_day(title: str, delay: DelaySpec) -> bool:
    """ "сегодня" never conflicts with the time; after "через 10 минут"
    neither does "завтра"."""
    for found in find_dates(tokenize(title), datetime.now()):
        harmless = found.offset is not None if delay.seconds is not None else found.offset == 0
        if not found.for_purpose and not harmless:
            return True
    return False


def _reminder(title: str, delay: DelaySpec, language: str, *, clause: bool = False) -> DelayedPlan:
    """`clause`: the title followed "что", so a day in it is what to be
    reminded of. Otherwise a day away from the clock time is ambiguous."""
    if not delay.dated and not clause and _names_another_day(title, delay):
        return Refused(msg.REMINDER_DATE_UNCLEAR)
    title = _LEADING_PREPOSITION_RE.sub("", title) if delay.dated else title
    params = {
        "title": title.strip() or t(msg.REMINDER_DEFAULT_TITLE, language),
        "event_time": delay.run_at.isoformat(),
        "remind_before_minutes": "0",
        "recurrence": RecurrenceRule.NONE.value,
        "category": None,
        "critical": False,
    }
    return RunNow(Command(name="calendar_create_event", params=params))


def _postponable(command: Command) -> DelayedPlan:
    if command.name in _UNSCHEDULABLE:
        return Refused(msg.CANNOT_POSTPONE)
    if command.name == "open_media":
        query = str(command.params.get("query", "")).strip()
        if not query:
            return Refused(msg.MEDIA_NEEDS_QUERY)
        return Postpone(
            Command(name=command.name, params={**command.params, "target": youtube.build_search_url(query)})
        )
    return Postpone(command)


def plan(delay: DelaySpec, language: str, dispatcher: CommandDispatcher) -> DelayedPlan:
    """Decides, once and fully locally, what a delayed utterance turns into.
    The AI classifier is skipped on purpose: it is slow, may need the network,
    and a remainder the local chain can't place is said back rather than
    guessed. Media gets its search URL now from the raw query, without the
    AI spelling fix, for the same reason."""
    reminder = _REMINDER_RE.match(delay.remainder)
    if reminder is not None:
        if is_recurring(delay.remainder):
            command = interpret(delay.remainder, language)
            if command is not None and command.name == "schedule_event":
                return NotDelayed()
            return Refused(msg.REMINDER_DATE_UNCLEAR)
        planned = _reminder(reminder.group("title") or "", delay, language, clause=reminder.group("clause") is not None)
    else:
        command = resolve_command(delay.remainder, language)
        if command is None:
            return Refused(msg.NOT_UNDERSTOOD)
        if command.name in _TIME_AWARE:
            return NotDelayed()
        if command.name == "schedule_event":
            if is_recurring(delay.remainder):
                return NotDelayed()
            planned = _reminder(str(command.params.get("raw_text", "")), delay, language)
        else:
            planned = _postponable(command)

    if isinstance(planned, (RunNow, Postpone)) and not dispatcher.is_registered(planned.command.name):
        return Refused(msg.UNKNOWN_COMMAND)
    return planned
