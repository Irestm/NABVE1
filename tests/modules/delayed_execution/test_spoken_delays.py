from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from modules.delayed_execution.command_parser import DelaySpec, UnclearDelay, extract_delay
from modules.delayed_execution.messages import when_text

_NOW = datetime(2026, 8, 30, 12, 0, 0)


def _spec(text: str, language: str) -> DelaySpec:
    spec = extract_delay(text, language, now=_NOW)
    assert isinstance(spec, DelaySpec), spec
    return spec


@pytest.mark.parametrize(
    ("text", "language", "remainder", "delta"),
    [
        ("выключи компьютер через два часа", "ru", "выключи компьютер", timedelta(hours=2)),
        ("открой браузер через пять минут", "ru", "открой браузер", timedelta(minutes=5)),
        ("открой браузер через двадцать пять минут", "ru", "открой браузер", timedelta(minutes=25)),
        ("сверни окно через одну минуту", "ru", "сверни окно", timedelta(minutes=1)),
        ("сверни окно через пару минут", "ru", "сверни окно", timedelta(minutes=2)),
        ("вимкни комп'ютер через дві години", "uk", "вимкни комп'ютер", timedelta(hours=2)),
        ("відкрий браузер через п’ять хвилин", "uk", "відкрий браузер", timedelta(minutes=5)),
        ("shut down the computer in two hours", "en", "shut down the computer", timedelta(hours=2)),
        ("open the browser in five minutes", "en", "open the browser", timedelta(minutes=5)),
        ("open the browser in twenty-five minutes", "en", "open the browser", timedelta(minutes=25)),
        ("open the browser in a minute", "en", "open the browser", timedelta(minutes=1)),
    ],
)
def test_numbers_said_in_words(text: str, language: str, remainder: str, delta: timedelta) -> None:
    spec = _spec(text, language)
    assert spec.remainder == remainder
    assert spec.run_at == _NOW + delta


@pytest.mark.parametrize(
    ("text", "language", "marker", "remainder"),
    [
        ("выключи компьютер через несколько минут", "ru", "через несколько минут", "выключи компьютер"),
        ("выключи компьютер через пятерку часов", "ru", "через пятерку часов", "выключи компьютер"),
        ("вимкни комп'ютер через кілька годин", "uk", "через кілька годин", "вимкни комп'ютер"),
        ("shut down the computer in a few hours", "en", "in a few hours", "shut down the computer"),
        ("shut down the computer after several minutes", "en", "after several minutes", "shut down the computer"),
        ("выключи компьютер в 25:00", "ru", "в 25:00", "выключи компьютер"),
        ("вимкни комп'ютер о 23:75", "uk", "о 23:75", "вимкни комп'ютер"),
        ("shut down the computer at 13 pm", "en", "at 13 pm", "shut down the computer"),
    ],
)
def test_unreadable_marker_is_unclear_not_immediate(text: str, language: str, marker: str, remainder: str) -> None:
    result = extract_delay(text, language, now=_NOW)
    assert result == UnclearDelay(marker=marker, remainder=remainder)


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("покажи логи за последние 5 минут", "ru"),
        ("show the logs in the last 5 minutes", "en"),
        ("увімкни світло у другій кімнаті", "uk"),
        ("открой файл в 2 колонки", "ru"),
        ("set the volume at 20 percent", "en"),
        ("открой сайт через браузер", "ru"),
    ],
)
def test_phrases_without_a_delay_stay_immediate(text: str, language: str) -> None:
    assert extract_delay(text, language, now=_NOW) is None


@pytest.mark.parametrize(
    ("text", "language", "expected", "remainder"),
    [
        ("выключи компьютер в 23:00", "ru", datetime(2026, 8, 30, 23, 0), "выключи компьютер"),
        ("открой почту в 7 утра", "ru", datetime(2026, 8, 31, 7, 0), "открой почту"),
        ("открой почту в 7 вечера", "ru", datetime(2026, 8, 30, 19, 0), "открой почту"),
        ("открой почту в 3 дня", "ru", datetime(2026, 8, 30, 15, 0), "открой почту"),
        ("выключи компьютер в 11 ночи", "ru", datetime(2026, 8, 30, 23, 0), "выключи компьютер"),
        ("выключи компьютер в час ночи", "ru", datetime(2026, 8, 31, 1, 0), "выключи компьютер"),
        ("открой почту в семь часов вечера", "ru", datetime(2026, 8, 30, 19, 0), "открой почту"),
        ("открой почту в 7 часов 30 минут", "ru", datetime(2026, 8, 31, 7, 30), "открой почту"),
        ("выключи компьютер в полночь", "ru", datetime(2026, 8, 31, 0, 0), "выключи компьютер"),
        ("выключи компьютер завтра в 13:00", "ru", datetime(2026, 8, 31, 13, 0), "выключи компьютер"),
        ("вимкни комп'ютер о 23:00", "uk", datetime(2026, 8, 30, 23, 0), "вимкни комп'ютер"),
        ("відкрий пошту о 7 ранку", "uk", datetime(2026, 8, 31, 7, 0), "відкрий пошту"),
        ("відкрий пошту о сьомій вечора", "uk", datetime(2026, 8, 30, 19, 0), "відкрий пошту"),
        ("відкрий пошту о двадцять першій", "uk", datetime(2026, 8, 30, 21, 0), "відкрий пошту"),
        ("shut down the computer at 11 pm", "en", datetime(2026, 8, 30, 23, 0), "shut down the computer"),
        ("shut down the computer at 11pm", "en", datetime(2026, 8, 30, 23, 0), "shut down the computer"),
        ("open the mail at 7 am", "en", datetime(2026, 8, 31, 7, 0), "open the mail"),
        ("open the mail at 7:30 p.m.", "en", datetime(2026, 8, 30, 19, 30), "open the mail"),
        ("open the mail at 12 am", "en", datetime(2026, 8, 31, 0, 0), "open the mail"),
        ("open the mail tomorrow at 6 pm", "en", datetime(2026, 8, 31, 18, 0), "open the mail"),
    ],
)
def test_clock_times(text: str, language: str, expected: datetime, remainder: str) -> None:
    spec = _spec(text, language)
    assert spec.run_at == expected
    assert spec.remainder == remainder
    assert spec.seconds is None


def test_clock_time_already_passed_today_moves_to_tomorrow() -> None:
    assert _spec("выключи компьютер в 11:59", "ru").run_at == datetime(2026, 8, 31, 11, 59)


@pytest.mark.parametrize(
    ("text", "language", "delta", "spoken"),
    [
        ("выключи компьютер через 2 часа 30 минут", "ru", timedelta(hours=2, minutes=30), "2 ч 30 мин"),
        ("выключи компьютер через 2 часа и 30 минут", "ru", timedelta(hours=2, minutes=30), "2 ч 30 мин"),
        ("выключи компьютер через час и 15 минут", "ru", timedelta(hours=1, minutes=15), "1 ч 15 мин"),
        ("выключи компьютер через полтора часа", "ru", timedelta(hours=1, minutes=30), "1 ч 30 мин"),
        ("выключи компьютер через два с половиной часа", "ru", timedelta(hours=2, minutes=30), "2 ч 30 мин"),
        ("выключи компьютер через час с половиной", "ru", timedelta(hours=1, minutes=30), "1 ч 30 мин"),
        ("выключи компьютер через полчаса", "ru", timedelta(minutes=30), "30 мин"),
        ("выключи компьютер через час", "ru", timedelta(hours=1), "час"),
        ("вимкни комп'ютер через дві години тридцять хвилин", "uk", timedelta(hours=2, minutes=30), "2 ч 30 мин"),
        ("вимкни комп'ютер через півтори години", "uk", timedelta(hours=1, minutes=30), "1 ч 30 мин"),
        ("вимкни комп'ютер через півгодини", "uk", timedelta(minutes=30), "30 мин"),
        ("вимкни комп'ютер через годину", "uk", timedelta(hours=1), "час"),
        ("shut it down in 2 hours 30 minutes", "en", timedelta(hours=2, minutes=30), "2 ч 30 мин"),
        ("shut it down in two hours and thirty minutes", "en", timedelta(hours=2, minutes=30), "2 ч 30 мин"),
        ("shut it down in an hour and a half", "en", timedelta(hours=1, minutes=30), "1 ч 30 мин"),
        ("shut it down in half an hour", "en", timedelta(minutes=30), "30 мин"),
        ("shut it down in an hour", "en", timedelta(hours=1), "час"),
        ("shut it down in 1.5 hours", "en", timedelta(hours=1, minutes=30), "1 ч 30 мин"),
    ],
)
def test_compound_intervals(text: str, language: str, delta: timedelta, spoken: str) -> None:
    spec = _spec(text, language)
    assert spec.run_at == _NOW + delta
    assert when_text(spec, "ru") == f"через {spoken}"


def test_compound_interval_is_spoken_in_every_language() -> None:
    spec = _spec("выключи компьютер через 2 часа 30 минут", "ru")
    assert when_text(spec, "uk") == "через 2 год 30 хв"
    assert when_text(spec, "en") == "in 2 h 30 min"


def test_a_following_command_is_not_eaten_by_the_connector() -> None:
    spec = _spec("выключи свет через 10 минут и открой браузер", "ru")
    assert spec.run_at == _NOW + timedelta(minutes=10)
    assert spec.remainder == "выключи свет и открой браузер"


@pytest.mark.parametrize(
    "text", ["выключи компьютер через 10 минут в 18 часов", "напомни в 18:00 через 10 минут позвонить"]
)
def test_delay_contradicting_the_clock_next_to_it_is_unclear(text: str) -> None:
    found = extract_delay(text, "ru", now=datetime(2026, 12, 18, 15, 0))

    assert isinstance(found, UnclearDelay)
    assert "10 минут" in found.marker and "18" in found.marker


def test_delay_agreeing_with_the_clock_uses_the_clock() -> None:
    found = extract_delay("выключи компьютер через час в 18:00", "ru", now=datetime(2026, 12, 18, 16, 58))

    assert isinstance(found, DelaySpec)
    assert (found.run_at, found.remainder) == (datetime(2026, 12, 18, 18, 0), "выключи компьютер")


def test_clock_inside_the_matter_does_not_conflict_with_the_delay() -> None:
    found = extract_delay("напомни через 10 минут что в 18:00 встреча", "ru", now=datetime(2026, 12, 18, 15, 0))

    assert isinstance(found, DelaySpec)
    assert (found.run_at, found.remainder) == (datetime(2026, 12, 18, 15, 10), "напомни что в 18:00 встреча")
