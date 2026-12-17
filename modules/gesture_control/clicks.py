from __future__ import annotations

from core.logger import get_logger
from modules.gesture_control.config import (
    CLICK_ENGAGE_FRAMES,
    CLICK_MAX_HOLD_SECONDS,
    CLICK_MEDIAN_WINDOW,
    CLICK_RELEASE_FRAMES,
    CLICK_REPEAT_LOCKOUT_S,
    CLICK_TAP_SECONDS,
    CLICK_USE_HULL,
    FIST_FALLBACK_RATIO,
    HULL_ENGAGE,
    HULL_RELEASE,
    MOVE_FINGER_RATIO,
    PRECLICK_DELTA,
    RIGHT_AFTER_LEFT_LOCKOUT_S,
    RIGHT_CLICK_FRAMES,
    RIGHT_CLICK_LOCKOUT_S,
    THUMB_GAP_MIN,
    THUMB_TUCKED_MAX,
)
from modules.gesture_control.cursor_controller import CursorController
from modules.gesture_control.signals import HandSignals, Latch, RollingMedian

logger = get_logger(__name__)


class ClickGestures:
    """Fist = left button (held while the fist is, which also drags),
    thumbs-up = right click.

    `smooth` has to be called on every frame, before `update`: it keeps the
    medians both clicks are decided on."""

    def __init__(self, cursor: CursorController, closing_threshold: float) -> None:
        self._cursor = cursor
        self.closing_threshold = closing_threshold
        self._fist_median = RollingMedian(CLICK_MEDIAN_WINDOW)
        self._gap_median = RollingMedian(CLICK_MEDIAN_WINDOW)
        self._hull_median = RollingMedian(CLICK_MEDIAN_WINDOW)
        self._fist = 0.0
        self._gap = 0.0
        self._hull = 0.0
        self._previous_fist: float | None = None
        self._fist_latch = Latch(CLICK_ENGAGE_FRAMES, CLICK_RELEASE_FRAMES)
        self._hull_latch = Latch(CLICK_ENGAGE_FRAMES, CLICK_RELEASE_FRAMES)
        self._pressed_at = 0.0
        self._repeat_blocked = False
        self._repeat_blocked_until = 0.0
        self._open_streak = 0
        self._right_streak = 0
        self._right_blocked_until = 0.0

    def smooth(self, signals: HandSignals) -> bool:
        """Returns whether the hand has started closing into a fist — the
        moment to freeze the pointer, before the curling finger drags it."""
        self._fist = self._fist_median.push(signals.fist)
        self._gap = self._gap_median.push(signals.index_middle_gap)
        self._hull = self._hull_median.push(signals.hull)
        previous, self._previous_fist = self._previous_fist, self._fist
        return previous is not None and previous - self._fist > PRECLICK_DELTA and self._fist < self.closing_threshold

    def update(self, signals: HandSignals, now: float) -> bool:
        """Returns whether the left button has just been pressed."""
        pressed = self._update_left(signals, now)
        self._update_right(signals, now)
        return pressed

    def block_after_open_palm(self, now: float) -> None:
        """A closing palm passes through a fist on its way to pointing."""
        self._block_repeat(now)
        self._fist_latch.cancel_engage()

    def release(self) -> None:
        """The hand is gone or the user took the mouse."""
        if self._cursor.is_holding:
            self._cursor.click_up()
            logger.info("Gesture click: released (hand lost / mouse override)")
        self._fist_latch.reset()
        self._hull_latch.reset()
        self._repeat_blocked = False
        self._previous_fist = None

    def _block_repeat(self, now: float) -> None:
        self._repeat_blocked = True
        self._repeat_blocked_until = now + CLICK_REPEAT_LOCKOUT_S

    def _update_left(self, signals: HandSignals, now: float) -> bool:
        thumb_tucked = signals.thumb_gap < THUMB_TUCKED_MAX
        fist_closed = thumb_tucked and signals.index < MOVE_FINGER_RATIO and signals.middle < MOVE_FINGER_RATIO
        fist_open = not thumb_tucked or signals.index > MOVE_FINGER_RATIO or signals.middle > MOVE_FINGER_RATIO
        hull_closed = CLICK_USE_HULL and self._hull <= HULL_ENGAGE
        hull_open = not CLICK_USE_HULL or self._hull >= HULL_RELEASE

        by_hull = self._hull_latch.update(engage=hull_closed, release=hull_open)
        by_fist = self._fist_latch.update(engage=fist_closed, release=fist_open)
        want_click = by_fist or by_hull

        self._open_streak = self._open_streak + 1 if fist_open and hull_open else 0
        if self._open_streak >= CLICK_RELEASE_FRAMES:
            self._repeat_blocked = False

        if not self._cursor.is_holding:
            if not want_click or (self._repeat_blocked and now < self._repeat_blocked_until):
                return False
            self._press(now, source="fist" if by_fist else "hull")
            return True

        held_for = now - self._pressed_at
        tapped = held_for > CLICK_TAP_SECONDS and not (fist_closed or hull_closed)
        if not want_click or tapped:
            self._lift(now)
            logger.info(
                "Gesture click: up after %.2fs%s (hull=%.3f pinch=%.3f fist=%.2f)",
                held_for,
                " [tap]" if tapped and want_click else "",
                self._hull,
                self._gap,
                self._fist,
            )
        elif held_for > CLICK_MAX_HOLD_SECONDS:
            self._lift(now)
            logger.warning(
                "Gesture click: force-released after %.1fs (hull=%.3f pinch=%.3f fist=%.2f)",
                held_for,
                self._hull,
                self._gap,
                self._fist,
            )
        return False

    def _press(self, now: float, *, source: str) -> None:
        self._cursor.click_down()
        self._pressed_at = now
        logger.info(
            "Gesture click: down via %s (hull=%.3f pinch=%.3f fist=%.2f)", source, self._hull, self._gap, self._fist
        )

    def _lift(self, now: float) -> None:
        """Also blocks the right click for a moment: an opening fist looks
        like a thumbs-up."""
        self._cursor.click_up()
        self._block_repeat(now)
        self._fist_latch.reset()
        self._hull_latch.reset()
        self._right_streak = 0
        self._right_blocked_until = now + RIGHT_AFTER_LEFT_LOCKOUT_S

    def _update_right(self, signals: HandSignals, now: float) -> None:
        """The block is lifted only by a frame without a thumbs-up, so one
        held thumbs-up is one click."""
        if self._fist > FIST_FALLBACK_RATIO or signals.thumb_gap < THUMB_GAP_MIN:
            self._right_streak = 0
            if now >= self._right_blocked_until:
                self._right_blocked_until = 0.0
            return
        if self._right_blocked_until != 0.0:
            return
        self._right_streak += 1
        if self._right_streak < RIGHT_CLICK_FRAMES or self._cursor.is_holding:
            return
        self._cursor.right_click()
        self._right_streak = 0
        self._right_blocked_until = now + RIGHT_CLICK_LOCKOUT_S
        self._fist_latch.cancel_engage()
        logger.info("Gesture click: RIGHT (thumbs-up, fist=%.2f thumb=%.2f)", self._fist, signals.thumb_gap)
