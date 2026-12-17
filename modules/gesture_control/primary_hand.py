from __future__ import annotations

from core.logger import get_logger
from modules.gesture_control.bone_fit import BoneModel
from modules.gesture_control.config import BONE_FIT_ENABLED, FIST_FALLBACK_RATIO
from modules.gesture_control.gesture_recognizer import finger_straightness, hand_centre
from modules.gesture_control.hand_tracker import Landmarks

logger = get_logger(__name__)


def _span(hand: Landmarks) -> float:
    xs = [point[0] for point in hand]
    ys = [point[1] for point in hand]
    return max(max(xs) - min(xs), max(ys) - min(ys))


def _squared_distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


class PrimaryHand:
    """Keeps following the same hand when several are in view, and steadies
    its landmarks with the learned bone lengths."""

    def __init__(self) -> None:
        self._bones = BoneModel()
        self._centre: tuple[float, float] | None = None

    @property
    def bones_ready(self) -> bool:
        return self._bones.ready

    def follow(self, hands: list[Landmarks], *, learn_bones: bool) -> Landmarks:
        hand = self._pick(hands)
        if BONE_FIT_ENABLED:
            if self._bones.ready:
                hand = self._bones.fit(hand)
            elif learn_bones:
                self._learn(hand)
        self._centre = hand_centre(hand)
        return hand

    def reset(self) -> None:
        self._centre = None

    def _pick(self, hands: list[Landmarks]) -> Landmarks:
        centre = self._centre
        if centre is None:
            return max(hands, key=_span)
        return min(hands, key=lambda hand: _squared_distance(hand_centre(hand), centre))

    def _learn(self, hand: Landmarks) -> None:
        self._bones.observe(hand, skip=max(finger_straightness(hand)) <= FIST_FALLBACK_RATIO)
        if self._bones.ready:
            logger.info("Gesture bone model: ready (%d clean frames)", self._bones.scanned)
