from __future__ import annotations

from modules.gesture_control.config import (
    SCROLL_DEADZONE_NORM,
    SCROLL_ENTER_FRAMES,
    SCROLL_EXIT_FRAMES,
    SCROLL_INVERT,
    SCROLL_MAX_CLICKS_PER_TICK,
    SCROLL_MID_WINDOW,
    SCROLL_MIDDLE_MIN,
    SCROLL_MIDDLE_STAY,
    SCROLL_STEP_NORM,
)
from modules.gesture_control.cursor_controller import CursorController
from modules.gesture_control.signals import HandSignals, Latch, RollingMedian


class ScrollGesture:
    """Index and middle fingers up: vertical travel of the hand turns the
    mouse wheel."""

    def __init__(self, cursor: CursorController) -> None:
        self._cursor = cursor
        self._middle = RollingMedian(SCROLL_MID_WINDOW)
        self._latch = Latch(SCROLL_ENTER_FRAMES, SCROLL_EXIT_FRAMES)
        self._anchor_y: float | None = None
        self._travel = 0.0

    def update(self, signals: HandSignals, *, palm_open: bool) -> bool:
        """Whether the hand is scrolling. Entering needs a straighter middle
        finger than staying, so the pose doesn't flicker at the border."""
        middle = self._middle.push(signals.middle)
        allowed = signals.index_up and not palm_open
        entering = allowed and middle > SCROLL_MIDDLE_MIN
        staying = allowed and middle > SCROLL_MIDDLE_STAY
        was_on = self._latch.on
        is_on = self._latch.update(engage=entering, release=not staying)
        if is_on and not was_on:
            self._anchor_y = None
            self._travel = 0.0
        return is_on and staying

    def turn_wheel(self, y: float) -> None:
        if self._anchor_y is None:
            self._anchor_y = y
        travel = y - self._anchor_y
        if abs(travel) > SCROLL_DEADZONE_NORM:
            self._travel += travel
            self._anchor_y = y
        clicks = int(self._travel / SCROLL_STEP_NORM)
        if clicks:
            clicks = max(-SCROLL_MAX_CLICKS_PER_TICK, min(SCROLL_MAX_CLICKS_PER_TICK, clicks))
            self._travel -= clicks * SCROLL_STEP_NORM
            self._cursor.scroll(clicks if SCROLL_INVERT else -clicks)

    def rest(self) -> None:
        """Not scrolling this frame: the next travel starts from wherever
        the hand is then."""
        self._anchor_y = None

    def reset(self) -> None:
        self._middle.reset()
        self._latch.reset()
        self._anchor_y = None
        self._travel = 0.0
