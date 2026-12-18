from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest

from core.dispatcher import CommandDispatcher
from modules.delayed_execution import messages as msg
from modules.delayed_execution import resolver
from modules.delayed_execution.command_parser import DelaySpec, UnclearDelay, extract_delay

_FRIDAY = datetime(2026, 12, 18, 15, 0)


def _dispatcher() -> CommandDispatcher:
    async def handler(params: dict[str, Any]) -> dict[str, Any]:
        return {}

    dispatcher = CommandDispatcher()
    for name in ("calendar_create_event", "shutdown"):
        dispatcher.register(name, handler)
    return dispatcher


def _plan(text: str, language: str, now: datetime = _FRIDAY) -> tuple[DelaySpec, resolver.DelayedPlan]:
    delay = extract_delay(text, language, now=now)
    assert isinstance(delay, DelaySpec)
    return delay, resolver.plan(delay, language, _dispatcher())


@pytest.mark.parametrize(
    ("text", "language", "expected", "title"),
    [
        ("напомни в пятницу в 18:00 позвонить маме", "ru", datetime(2026, 12, 18, 18), "позвонить маме"),
        ("напомни в пятницу в 10:00 позвонить маме", "ru", datetime(2026, 12, 25, 10), "позвонить маме"),
        ("напомни в следующую пятницу в 18:00 про отчёт", "ru", datetime(2026, 12, 25, 18), "отчёт"),
        ("напомни о встрече в понедельник в 9 утра", "ru", datetime(2026, 12, 21, 9), "встрече"),
        ("поставь напоминание на субботу в 12:30 обед", "ru", datetime(2026, 12, 19, 12, 30), "обед"),
        ("напомни 25 декабря в 18:00 купить торт", "ru", datetime(2026, 12, 25, 18), "купить торт"),
        ("напомни 5 января в 9 утра забрать ёлку", "ru", datetime(2027, 1, 5, 9), "забрать ёлку"),
        ("напомни двадцать пятого декабря в 7 вечера торт", "ru", datetime(2026, 12, 25, 19), "торт"),
        ("напомни 31 числа в 10:00 итоги", "ru", datetime(2026, 12, 31, 10), "итоги"),
        ("напомни 25.12.2027 в 18:00 торт", "ru", datetime(2027, 12, 25, 18), "торт"),
        ("напомни послезавтра в 9 утра посылка", "ru", datetime(2026, 12, 20, 9), "посылка"),
        ("напомни завтра позвонить маме в 18:00", "ru", datetime(2026, 12, 19, 18), "позвонить маме"),
        ("нагадай мені в середу о 18:00 подзвонити", "uk", datetime(2026, 12, 23, 18), "подзвонити"),
        ("нагадай п'ятого січня о сьомій вечора про зустріч", "uk", datetime(2027, 1, 5, 19), "зустріч"),
        ("remind me on friday at 6 pm to call mom", "en", datetime(2026, 12, 18, 18), "call mom"),
        ("remind me on december 25th at 9 am to buy a cake", "en", datetime(2026, 12, 25, 9), "buy a cake"),
        ("remind me the day after tomorrow at 10 am to pay", "en", datetime(2026, 12, 20, 10), "pay"),
    ],
)
def test_reminder_on_a_day(text: str, language: str, expected: datetime, title: str) -> None:
    delay, planned = _plan(text, language)

    assert delay.run_at == expected and delay.dated
    assert isinstance(planned, resolver.RunNow)
    assert planned.command.params["title"] == title
    assert planned.command.params["event_time"] == expected.isoformat()


@pytest.mark.parametrize(
    ("text", "title"),
    [
        ("напомни в 18:00 купить билеты на пятницу", "купить билеты на пятницу"),
        ("напомни в 18:00 что в субботу экзамен", "в субботу экзамен"),
        ("напомни в 18:00 позвонить сегодня маме", "позвонить сегодня маме"),
        ("напомни в 18:00 сдать отчёт до 25 декабря", "сдать отчёт до 25 декабря"),
    ],
)
def test_a_day_of_the_matter_itself_does_not_move_the_reminder(text: str, title: str) -> None:
    delay, planned = _plan(text, "ru")

    assert delay.run_at == datetime(2026, 12, 18, 18)
    assert isinstance(planned, resolver.RunNow) and planned.command.params["title"] == title


@pytest.mark.parametrize(
    "text",
    [
        "напомни 31 февраля в 18:00 торт",
        "напомни 1 января 2020 года в 18:00 торт",
        "напомни сегодня в 10:00 позвонить",
    ],
)
def test_impossible_or_past_day_is_unclear(text: str) -> None:
    assert isinstance(extract_delay(text, "ru", now=_FRIDAY), UnclearDelay)


def test_day_away_from_the_time_is_refused() -> None:
    _, planned = _plan("напомни позвонить в субботу маме в 18:00", "ru")

    assert planned == resolver.Refused(msg.REMINDER_DATE_UNCLEAR)


def test_recurring_reminder_never_becomes_a_single_one() -> None:
    assert _plan("напомни мне каждую пятницу в 18:00 сдать отчёт", "ru")[1] == resolver.NotDelayed()
    assert _plan("напомни каждый день в 9 утра пить воду", "ru")[1] == resolver.Refused(msg.REMINDER_DATE_UNCLEAR)


def test_leap_day_waits_for_a_leap_year() -> None:
    delay, _ = _plan("напомни 29 февраля в 10:00 день рождения", "ru")

    assert delay.run_at == datetime(2028, 2, 29, 10)


def test_command_is_postponed_to_a_day_and_says_it() -> None:
    delay, planned = _plan("выключи компьютер в субботу в 23:00", "ru")

    assert isinstance(planned, resolver.Postpone) and planned.command.name == "shutdown"
    assert msg.when_text(delay, "ru") == "19.12.2026 в 23:00"
