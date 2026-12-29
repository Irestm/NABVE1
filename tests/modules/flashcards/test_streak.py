from __future__ import annotations

from datetime import date, timedelta

import pytest

from core.i18n import language_scope
from modules.flashcards import streak

TODAY = date(2026, 12, 29)


@pytest.mark.parametrize(
    "gap, status, days",
    [(0, "active", 12), (1, "active", 12), (2, "yellow", 12), (3, "red", 12), (4, "last_chance", 12), (5, "none", 0)],
)
def test_status_follows_missed_days(gap: int, status: str, days: int) -> None:
    current = streak.current(12, TODAY - timedelta(days=gap), TODAY)
    assert (current.status, current.days) == (status, days)
    assert (current.note is not None) == (status in ("yellow", "red", "last_chance"))


def test_advance_same_day_next_day_and_reset() -> None:
    assert streak.advance(0, None, TODAY) == (1, True, False)
    assert streak.advance(3, TODAY, TODAY) == (3, False, False)
    assert streak.advance(3, TODAY + timedelta(days=1), TODAY) == (3, False, False)
    assert streak.advance(3, TODAY - timedelta(days=4), TODAY) == (4, True, False)
    assert streak.advance(3, TODAY - timedelta(days=5), TODAY) == (1, True, True)


@pytest.mark.parametrize("days, filled", [(0, 0), (1, 1), (10, 10), (11, 1), (25, 5)])
def test_cycle_day(days: int, filled: int) -> None:
    assert streak.cycle_day(days) == filled


@pytest.mark.parametrize("days, emoji", [(10, "🌱"), (100, "👑"), (110, "💎"), (200, "💎")])
def test_every_tenth_day_brings_an_achievement(days: int, emoji: str) -> None:
    earned = streak.new_day(days, after_reset=False)
    assert earned.achievement_emoji == emoji and earned.filled == 10
    assert streak.new_day(days + 1, after_reset=False).achievement_emoji is None


def test_achievements_add_up_and_follow_the_interface_language() -> None:
    assert streak.current(25, TODAY, TODAY).achievements == ("🌱", "🌿")
    with language_scope("uk"):
        assert streak.new_day(10, after_reset=False).achievement_name == "Паросток"
