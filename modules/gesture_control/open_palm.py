from __future__ import annotations

from modules.gesture_control.config import OPEN_PALM_FRAMES, OPEN_PALM_THUMB_MIN, OPEN_PALM_WINDOW
from modules.gesture_control.signals import HandSignals, RollingMedian


class OpenPalm:
    """The resting pose: while the palm is open nothing moves or clicks."""

    def __init__(self) -> None:
        self._thumb = RollingMedian(OPEN_PALM_WINDOW)
        self._streak = 0
        self._was_open = False

    def update(self, signals: HandSignals) -> tuple[bool, bool]:
        """(the palm is open, it has just closed)."""
        thumb = self._thumb.push(signals.thumb_gap)
        self._streak = self._streak + 1 if signals.index_up and thumb >= OPEN_PALM_THUMB_MIN else 0
        is_open = self._streak >= OPEN_PALM_FRAMES
        just_closed = self._was_open and not is_open
        self._was_open = is_open
        return is_open, just_closed

    def reset(self) -> None:
        """Keeps `_was_open`: a palm that vanished and came back as another
        pose still counts as just closed."""
        self._thumb.reset()
        self._streak = 0
