from __future__ import annotations

import threading
from collections.abc import Callable

from core.i18n import announcement_language, t
from modules.gesture_control import calibration
from modules.gesture_control import messages as msg
from modules.gesture_control.overlay_state import overlay_state
from modules.gesture_control.signals import HandSignals


class CalibrationRequests:
    """Set by the controller from any thread, consumed by the worker."""

    def __init__(self) -> None:
        self.start = threading.Event()
        self.cancel = threading.Event()

    def clear(self) -> None:
        self.start.clear()
        self.cancel.clear()


class CalibrationRun:
    """Runs the training wizard inside the gesture worker: speaks its
    prompts and shows its progress on the overlay."""

    def __init__(self, requests: CalibrationRequests, announce: Callable[[str], None]) -> None:
        self._requests = requests
        self._announce = announce
        self._session: calibration.CalibrationSession | None = None

    @property
    def is_active(self) -> bool:
        return self._session is not None

    def handle_requests(self, px_per_norm: float) -> None:
        if self._requests.start.is_set():
            self._requests.start.clear()
            self._session = calibration.CalibrationSession(px_per_norm=px_per_norm)
            self._show(self._session)
        if self._requests.cancel.is_set():
            self._requests.cancel.clear()
            if self._session is not None:
                self._finish()
                self._announce(t(msg.CALIBRATION_CANCELLED, announcement_language()))

    def observe(self, signals: HandSignals, brightness: float) -> calibration.AppliedCalibration | None:
        """Returns the settings to apply once the wizard is completed."""
        session = self._session
        if session is None:
            return None
        session.observe(
            calibration.CalibrationFrame(
                tip=signals.tip,
                index_middle_gap=signals.index_middle_gap,
                pointing=signals.index_up,
                brightness=brightness,
                fist=signals.fist,
            )
        )
        self._show(session)
        if not session.done:
            return None
        self._finish()
        return None if session.aborted else session.persist()

    def _show(self, session: calibration.CalibrationSession) -> None:
        message = session.take_announcement()
        if message:
            self._announce(message)
        overlay_state.set_calibration(session.progress())

    def _finish(self) -> None:
        self._session = None
        overlay_state.set_calibration(None)
