from __future__ import annotations

from dataclasses import dataclass

from modules.gesture_control.config import (
    CLICK_GAP_MAX,
    FIST_SCORE_MAX,
    FIST_SCORE_MIN,
    HULL_SCORE_MAX,
    MOVE_FINGER_RATIO,
)
from modules.gesture_control.gesture_recognizer import (
    finger_straightness,
    hull_compactness,
    index_middle_gap,
    index_tip,
    median,
    thumb_gap,
)
from modules.gesture_control.hand_tracker import Landmarks


@dataclass(frozen=True)
class HandSignals:
    """Everything the gestures read from one frame of one hand. Finger
    values are straightness (~0.4 curled .. ~1.0 straight)."""

    tip: tuple[float, float]
    index: float
    middle: float
    ring: float
    pinky: float
    thumb_gap: float
    fist: float
    index_middle_gap: float
    hull: float

    @property
    def index_up(self) -> bool:
        return self.index > MOVE_FINGER_RATIO


def read_signals(hand: Landmarks) -> HandSignals:
    """`fist` averages the two middle finger values, so that one badly
    tracked finger can't open or close the fist by itself."""
    index, middle, ring, pinky = finger_straightness(hand)
    ordered = sorted((index, middle, ring, pinky))
    return HandSignals(
        tip=index_tip(hand),
        index=index,
        middle=middle,
        ring=ring,
        pinky=pinky,
        thumb_gap=thumb_gap(hand),
        fist=min(FIST_SCORE_MAX, max(FIST_SCORE_MIN, 0.5 * (ordered[1] + ordered[2]))),
        index_middle_gap=min(CLICK_GAP_MAX, index_middle_gap(hand)),
        hull=min(HULL_SCORE_MAX, hull_compactness(hand)),
    )


class RollingMedian:
    def __init__(self, window: int) -> None:
        self._window = window
        self._values: list[float] = []

    def push(self, value: float) -> float:
        self._values.append(value)
        if len(self._values) > self._window:
            self._values.pop(0)
        return median(self._values)

    def reset(self) -> None:
        self._values = []


class Latch:
    """An on/off pose that needs several frames in a row to switch either
    way, so a single misread frame can't toggle it."""

    def __init__(self, engage_frames: int, release_frames: int) -> None:
        self._engage_frames = engage_frames
        self._release_frames = release_frames
        self._streak = 0
        self.on = False

    def update(self, *, engage: bool, release: bool) -> bool:
        self._streak = self._streak + 1 if (release if self.on else engage) else 0
        if self._streak >= (self._release_frames if self.on else self._engage_frames):
            self.on = not self.on
            self._streak = 0
        return self.on

    def cancel_engage(self) -> None:
        """Starts counting afresh if the pose was about to switch on."""
        if not self.on:
            self._streak = 0

    def reset(self) -> None:
        self.on = False
        self._streak = 0
