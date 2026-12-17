from __future__ import annotations

import pytest

from modules.gesture_control import pointer as pointer_module
from modules.gesture_control.clicks import ClickGestures
from modules.gesture_control.config import CLICK_REPEAT_LOCKOUT_S, RIGHT_CLICK_FRAMES, RIGHT_CLICK_LOCKOUT_S
from modules.gesture_control.diagnostics import GestureDiagnostics
from modules.gesture_control.open_palm import OpenPalm
from modules.gesture_control.pointer import Pointer
from modules.gesture_control.signals import HandSignals, Latch, RollingMedian

_FULL_FRAME = (0.0, 1.0, 0.0, 1.0)


class _Cursor:
    def __init__(self) -> None:
        self.screen_size = (1000, 1000)
        self.pos = (0, 0)
        self.is_holding = False
        self.downs = 0
        self.rights = 0

    def current_pos(self) -> tuple[int, int]:
        return self.pos

    def move_cursor(self, x: int, y: int) -> None:
        self.pos = (x, y)

    def sync_last_set(self) -> None:
        pass

    def click_down(self) -> None:
        self.is_holding = True
        self.downs += 1

    def click_up(self) -> None:
        self.is_holding = False

    def right_click(self) -> None:
        self.rights += 1


def _signals(*, finger: float = 1.0, thumb_gap: float = 0.1) -> HandSignals:
    return HandSignals(
        tip=(0.5, 0.5),
        index=finger,
        middle=0.4,
        ring=0.4,
        pinky=0.4,
        thumb_gap=thumb_gap,
        fist=0.4,
        index_middle_gap=0.5,
        hull=1.0,
    )


_POINT = _signals()
_FIST = _signals(finger=0.4)
_THUMBS_UP = _signals(finger=0.4, thumb_gap=0.6)
_PALM = _signals(thumb_gap=0.6)


def _feed(clicks: ClickGestures, signals: HandSignals, frames: int, now: float) -> None:
    for _ in range(frames):
        clicks.smooth(signals)
        clicks.update(signals, now)


def test_latch_ignores_a_single_misread_frame_both_ways() -> None:
    latch = Latch(engage_frames=3, release_frames=2)
    poses = [True, True, False, True, True, True, False, True, False, False]
    states = [latch.update(engage=pose, release=not pose) for pose in poses]
    assert states == [False, False, False, False, False, True, True, True, True, False]


def test_rolling_median_drops_a_spike_and_forgets_old_values() -> None:
    values = RollingMedian(3)
    assert [values.push(value) for value in (1.0, 9.0, 1.0, 2.0, 2.0)] == [1.0, 9.0, 1.0, 2.0, 2.0]


def test_open_palm_reports_closing_once() -> None:
    palm = OpenPalm()
    opened = [palm.update(_PALM) for _ in range(4)]
    assert opened[-1] == (True, False)
    closing = [palm.update(_POINT) for _ in range(6)]
    assert [just_closed for _is_open, just_closed in closing].count(True) == 1
    assert closing[-1] == (False, False)


def test_fist_right_after_an_open_palm_is_not_a_click() -> None:
    cursor = _Cursor()
    clicks = ClickGestures(cursor, 0.6)  # type: ignore[arg-type]
    clicks.block_after_open_palm(10.0)
    _feed(clicks, _FIST, 10, 10.1)
    assert cursor.downs == 0
    _feed(clicks, _FIST, 1, 10.0 + CLICK_REPEAT_LOCKOUT_S)
    assert cursor.downs == 1


def test_one_held_thumbs_up_is_one_right_click() -> None:
    cursor = _Cursor()
    clicks = ClickGestures(cursor, 0.6)  # type: ignore[arg-type]
    _feed(clicks, _THUMBS_UP, RIGHT_CLICK_FRAMES, 10.0)
    later = 10.0 + RIGHT_CLICK_LOCKOUT_S + 1.0
    _feed(clicks, _THUMBS_UP, 10, later)
    assert cursor.rights == 1
    _feed(clicks, _POINT, 1, later)
    _feed(clicks, _THUMBS_UP, RIGHT_CLICK_FRAMES, later)
    assert cursor.rights == 2


def test_pointer_caps_a_single_step(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pointer_module, "MAX_CURSOR_STEP_PX", 50)
    cursor = _Cursor()
    pointer = Pointer(cursor, _FULL_FRAME, 2, GestureDiagnostics(0.0))  # type: ignore[arg-type]
    pointer.update((1.0, 0.0), pointing=True)
    assert cursor.pos == (50, 0)


def test_pointer_does_not_jump_to_a_hand_that_reappeared_elsewhere() -> None:
    cursor = _Cursor()
    cursor.pos = (100, 100)
    pointer = Pointer(cursor, _FULL_FRAME, 0, GestureDiagnostics(0.0))  # type: ignore[arg-type]
    pointer.reset()
    pointer.update((0.9, 0.9), pointing=True)
    assert abs(cursor.pos[0] - 100) < 15
