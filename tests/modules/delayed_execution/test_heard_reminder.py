from __future__ import annotations

from datetime import datetime

import pytest

from modules.delayed_execution import heard_reminder
from modules.delayed_execution.command_parser import DelaySpec, extract_delay


@pytest.mark.parametrize(
    ("heard", "clean"),
    [
        ("Напомню воскресенье 12 часов полить цветы.", "Напомни в воскресенье в 12 часов полить цветы."),
        ("Напомню воскресенье двенадцать часов полить цветы", "Напомни в воскресенье в 12 часов полить цветы"),
        ("Напомни мне среда 18:30 купить хлеб", "Напомни мне в среду в 18:30 купить хлеб"),
        ("Напомню завтра 9 часов утра позвонить маме", "Напомни завтра в 9 часов утра позвонить маме"),
        ("Напомню в пятницу в 18:00 сдать отчёт", "Напомни в пятницу в 18:00 сдать отчёт"),
        ("Нагадаю неділя о 12:00 полити квіти", "Нагадай в неділю о 12:00 полити квіти"),
        ("Нагадай п'ятниця 18:00 купити хліб", "Нагадай в п'ятницю в 18:00 купити хліб"),
    ],
)
def test_a_slightly_spoilt_reminder_means_the_same_as_a_clean_one(heard: str, clean: str) -> None:
    found = heard_reminder.extract_heard_reminder(heard, "ru")
    expected = extract_delay(clean, "ru")

    assert isinstance(found, DelaySpec) and isinstance(expected, DelaySpec)
    assert (found.run_at, found.remainder, found.dated) == (expected.run_at, expected.remainder, expected.dated)
    assert found.run_at > datetime.now()


@pytest.mark.parametrize(
    "text",
    [
        "Напомни в воскресенье в 12 часов полить цветы",
        "Напомни завтра в 18:00 позвонить маме",
        "Напомни через 10 минут выключить чайник",
        "Напомню позже",
        "напомни завтра",
        "расскажи про воскресенье 12 часов",
        "открой калькулятор через 5 минут",
    ],
)
def test_a_clean_or_unrelated_phrase_is_left_alone(text: str) -> None:
    assert heard_reminder.extract_heard_reminder(text, "ru") is None
