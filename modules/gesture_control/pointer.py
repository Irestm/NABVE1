from __future__ import annotations

import math

from modules.gesture_control.config import (
    ABS_FOLLOW_RATE,
    CLICK_FREEZE_FRAMES,
    CLUTCH_DECAY,
    MAX_CURSOR_STEP_FRAC,
    MAX_CURSOR_STEP_PX,
    PRECLICK_FREEZE_FRAMES,
)
from modules.gesture_control.cursor_controller import CursorController, map_hand_to_screen
from modules.gesture_control.diagnostics import GestureDiagnostics

Bounds = tuple[float, float, float, float]


class Pointer:
    """Moves the system cursor to where the finger points. `bounds` is the
    part of the camera frame that maps onto the whole screen.

    After a pause (another pose, a lost hand, the physical mouse) the hand
    is rarely where the cursor was left, so the gap between them is taken as
    an offset that fades out instead of making the cursor jump."""

    def __init__(
        self, cursor: CursorController, bounds: Bounds, deadzone_px: int, diagnostics: GestureDiagnostics
    ) -> None:
        self._cursor = cursor
        self._diagnostics = diagnostics
        self.bounds = bounds
        self.deadzone_px = deadzone_px
        self.max_step_px = min(MAX_CURSOR_STEP_FRAC * min(cursor.screen_size), float(MAX_CURSOR_STEP_PX))
        self._offset = (0.0, 0.0)
        self._reanchor = False
        self._click_freeze = 0
        self._preclick_freeze = 0

    @property
    def px_per_norm(self) -> float:
        return self._cursor.screen_size[0] / max(self.bounds[1] - self.bounds[0], 1e-6)

    @property
    def frozen_by_click(self) -> bool:
        return self._click_freeze > 0

    @property
    def frozen_before_click(self) -> bool:
        return self._preclick_freeze > 0

    def freeze_for_click(self) -> None:
        self._click_freeze = CLICK_FREEZE_FRAMES

    def freeze_before_click(self) -> None:
        self._preclick_freeze = PRECLICK_FREEZE_FRAMES

    def count_down_freezes(self) -> None:
        self._click_freeze = max(0, self._click_freeze - 1)
        self._preclick_freeze = max(0, self._preclick_freeze - 1)

    def reanchor(self) -> None:
        self._reanchor = True

    def reset(self) -> None:
        self._click_freeze = 0
        self._preclick_freeze = 0
        self._offset = (0.0, 0.0)
        self._reanchor = True

    def update(self, point: tuple[float, float], *, pointing: bool) -> None:
        """A held button keeps the cursor moving in any pose: that's a
        drag."""
        dragging = self._cursor.is_holding
        if not pointing and not dragging:
            self._reanchor = True
            self._cursor.sync_last_set()
        elif self.frozen_by_click or (self.frozen_before_click and not dragging):
            self._cursor.sync_last_set()
        else:
            self._follow(point)

    def _follow(self, point: tuple[float, float]) -> None:
        width, height = self._cursor.screen_size
        target_x, target_y = map_hand_to_screen(point, (width, height), self.bounds)
        x, y = self._cursor.current_pos()
        if self._reanchor:
            self._reanchor = False
            self._offset = (x - target_x, y - target_y)
        self._offset = (self._offset[0] * CLUTCH_DECAY, self._offset[1] * CLUTCH_DECAY)
        goal_x = min(width - 1.0, max(0.0, target_x + self._offset[0]))
        goal_y = min(height - 1.0, max(0.0, target_y + self._offset[1]))
        self._step_to(x + ABS_FOLLOW_RATE * (goal_x - x), y + ABS_FOLLOW_RATE * (goal_y - y))

    def _step_to(self, x: float, y: float) -> None:
        """One bad frame can't fling the cursor across the display: the step
        is capped. Steps inside the deadzone are dropped, but the reference
        for noticing the physical mouse is refreshed either way."""
        from_x, from_y = self._cursor.current_pos()
        dx, dy = x - from_x, y - from_y
        distance = math.hypot(dx, dy)
        clamped = distance > self.max_step_px > 0
        if clamped:
            scale = self.max_step_px / distance
            x, y = from_x + dx * scale, from_y + dy * scale
            dx, dy = x - from_x, y - from_y
        moved = abs(dx) >= self.deadzone_px or abs(dy) >= self.deadzone_px
        if moved:
            self._cursor.move_cursor(int(round(x)), int(round(y)))
        else:
            self._cursor.sync_last_set()
        self._diagnostics.record_step(math.hypot(dx, dy), clamped=clamped, moved=moved)
