from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest

from core.dispatcher import CommandDispatcher
from core.voice.flows.registry import COMMAND_FLOWS
from core.voice.intent import Command
from modules.delayed_execution import messages as msg
from modules.delayed_execution import resolver
from modules.delayed_execution.command_parser import DelaySpec

_RUN_AT = datetime(2026, 8, 30, 12, 10)


def _dispatcher(*names: str) -> CommandDispatcher:
    async def _handler(_params: dict[str, Any]) -> dict[str, Any]:
        return {}

    dispatcher = CommandDispatcher()
    for name in names:
        dispatcher.register(name, _handler, dangerous=False, description="")
    return dispatcher


def _delay(remainder: str) -> DelaySpec:
    return DelaySpec(run_at=_RUN_AT, remainder=remainder, seconds=600)


@pytest.mark.parametrize(
    ("remainder", "language", "title"),
    [
        ("напомни позвонить маме", "ru", "позвонить маме"),
        ("напомни мне о встрече", "ru", "встрече"),
        ("нагадай подзвонити мамі", "uk", "подзвонити мамі"),
        ("нагадай мені про зустріч", "uk", "зустріч"),
        ("remind me to call mom", "en", "call mom"),
    ],
)
def test_reminder_becomes_a_calendar_event_at_the_delay_time(remainder: str, language: str, title: str) -> None:
    planned = resolver.plan(_delay(remainder), language, _dispatcher("calendar_create_event"))

    assert isinstance(planned, resolver.RunNow)
    assert planned.command.name == "calendar_create_event"
    assert planned.command.params["title"] == title
    assert planned.command.params["event_time"] == _RUN_AT.isoformat()
    assert planned.command.params["remind_before_minutes"] == "0"


@pytest.mark.parametrize(
    ("remainder", "language", "title"),
    [("напомни мне", "ru", "Напоминание"), ("нагадай мені", "uk", "Нагадування"), ("remind me", "en", "Reminder")],
)
def test_reminder_without_text_gets_a_default_title(remainder: str, language: str, title: str) -> None:
    planned = resolver.plan(_delay(remainder), language, _dispatcher("calendar_create_event"))

    assert isinstance(planned, resolver.RunNow)
    assert planned.command.params["title"] == title


def test_schedule_event_from_the_interpreter_is_routed_to_the_calendar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        resolver, "resolve_command", lambda text, language: Command("schedule_event", {"raw_text": "полить цветы"})
    )
    planned = resolver.plan(_delay("запиши в планировщик полить цветы"), "ru", _dispatcher("calendar_create_event"))

    assert isinstance(planned, resolver.RunNow)
    assert planned.command.params["title"] == "полить цветы"


@pytest.mark.parametrize(
    "remainder", ["напомни мне в пятницу позвонить", "нагадай мені в середу подзвонити", "remind me on friday to call"]
)
def test_reminder_with_its_own_date_is_refused(remainder: str) -> None:
    planned = resolver.plan(_delay(remainder), "ru", _dispatcher("calendar_create_event"))

    assert planned == resolver.Refused(msg.REMINDER_DATE_UNCLEAR)


def test_command_unknown_to_the_dispatcher_is_refused_not_queued(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(resolver, "resolve_command", lambda text, language: Command("mystery", {}))

    assert resolver.plan(_delay("сделай загадку"), "ru", _dispatcher()) == resolver.Refused(msg.UNKNOWN_COMMAND)


def test_reminder_without_a_calendar_is_refused() -> None:
    planned = resolver.plan(_delay("напомни позвонить маме"), "ru", _dispatcher())

    assert planned == resolver.Refused(msg.UNKNOWN_COMMAND)


@pytest.mark.parametrize(
    ("remainder", "language"),
    [("включи музыку", "ru"), ("увімкни музику", "uk"), ("play music", "en")],
)
def test_media_without_a_query_is_refused(remainder: str, language: str) -> None:
    planned = resolver.plan(_delay(remainder), language, _dispatcher("open_media"))

    assert planned == resolver.Refused(msg.MEDIA_NEEDS_QUERY)


def test_media_with_a_query_is_postponed_with_its_target_ready(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        resolver, "resolve_command", lambda text, language: Command("open_media", {"kind": "music", "query": "queen"})
    )
    planned = resolver.plan(_delay("включи музыку queen"), "ru", _dispatcher("open_media"))

    assert isinstance(planned, resolver.Postpone)
    assert planned.command.params["target"] == "https://www.youtube.com/results?search_query=queen"


def test_multi_turn_command_is_refused_as_not_postponable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(resolver, "resolve_command", lambda text, language: Command("start_board_game", {}))

    planned = resolver.plan(_delay("сыграем партию"), "ru", _dispatcher("start_board_game"))

    assert planned == resolver.Refused(msg.CANNOT_POSTPONE)


def test_every_voice_flow_command_is_either_prepared_or_refused() -> None:
    prepared_here = {"open_app", "open_media", "schedule_event"}
    assert set(COMMAND_FLOWS) - prepared_here <= resolver._UNSCHEDULABLE


def test_time_words_of_a_weather_question_are_not_a_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(resolver, "resolve_command", lambda text, language: Command("weather_get", {}))

    planned = resolver.plan(_delay("какая погода"), "ru", _dispatcher("weather_get"))

    assert planned == resolver.NotDelayed()


def test_unresolved_remainder_is_refused() -> None:
    planned = resolver.plan(_delay("абракадабра бумс"), "ru", _dispatcher())

    assert isinstance(planned, resolver.Refused)
