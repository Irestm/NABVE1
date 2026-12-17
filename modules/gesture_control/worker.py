from __future__ import annotations

import threading
import time
from collections.abc import Callable

from core.i18n import announcement_language, t
from core.logger import get_logger
from modules.gesture_control import calibration
from modules.gesture_control import messages as msg
from modules.gesture_control.calibration_run import CalibrationRequests, CalibrationRun
from modules.gesture_control.clicks import ClickGestures
from modules.gesture_control.config import (
    DEFAULT_TRACKING_ZONE,
    FIST_LOST_GRACE_FRAMES,
    HAND_LOST_ALERT_FRAMES,
    HAND_LOST_COAST_FRAMES,
    HAND_LOST_VOICE_COOLDOWN_S,
    HAND_WARMUP_FRAMES,
    PHYSICAL_MOUSE_OVERRIDE_SECONDS,
    PHYSICAL_MOUSE_THRESHOLD_PX,
    PROCESSING_FPS,
)
from modules.gesture_control.cursor_controller import CursorController, bounds_from_zone
from modules.gesture_control.cursor_zoom import cursor_zoom
from modules.gesture_control.diagnostics import DiagnosticsContext, GestureDiagnostics
from modules.gesture_control.hand_tracker import FrameResult, HandTracker
from modules.gesture_control.one_euro_filter import OneEuroFilter
from modules.gesture_control.open_palm import OpenPalm
from modules.gesture_control.overlay_state import overlay_state
from modules.gesture_control.pointer import Pointer
from modules.gesture_control.primary_hand import PrimaryHand
from modules.gesture_control.scroll import ScrollGesture
from modules.gesture_control.signals import HandSignals, read_signals

logger = get_logger(__name__)


class GestureWorker:
    """The gesture loop: camera frame in, cursor actions out. Each gesture
    keeps its own state in its own class; this one decides the order they
    run in and when all of them have to start over. Runs on the thread that
    calls run()."""

    def __init__(
        self,
        tracker: HandTracker,
        cursor: CursorController,
        *,
        stop_event: threading.Event,
        calibration_requests: CalibrationRequests,
        announce: Callable[[str], None],
        on_frame: Callable[[FrameResult], None],
    ) -> None:
        self._tracker = tracker
        self._cursor = cursor
        self._stop_event = stop_event
        self._announce = announce
        self._on_frame = on_frame
        self._frame_interval = 1.0 / PROCESSING_FPS

        min_cutoff = calibration.load_min_cutoff()
        deadzone_px = calibration.load_deadzone_px()
        zone_bounds = calibration.load_zone_bounds()
        click_engage, self._click_release = calibration.load_click_gap_thresholds()

        self._diagnostics = GestureDiagnostics(time.monotonic())
        self._pointer = Pointer(
            cursor, zone_bounds or bounds_from_zone(DEFAULT_TRACKING_ZONE), deadzone_px, self._diagnostics
        )
        self._filter = OneEuroFilter(min_cutoff=min_cutoff)
        self._hand = PrimaryHand()
        self._open_palm = OpenPalm()
        self._scroll = ScrollGesture(cursor)
        self._clicks = ClickGestures(cursor, click_engage)
        self._calibration = CalibrationRun(calibration_requests, announce)

        self._camera_ready = False
        self._announced = False
        self._frames_with_hand = 0
        self._frames_without_hand = 0
        self._hand_loss_alerted = False
        self._hand_loss_voiced_at = float("-inf")
        self._mouse_override_until = 0.0

        logger.info(
            "Gesture: absolute + finger-state | zone %s%s | click-gap %.2f/%.2f | deadzone %dpx cutoff %.2f",
            tuple(round(bound, 2) for bound in self._pointer.bounds),
            " (calibrated)" if zone_bounds else "",
            click_engage,
            self._click_release,
            deadzone_px,
            min_cutoff,
        )

    def run(self) -> None:
        """Returns when stopped; raises CameraUnavailable if the camera is
        gone for good."""
        while not self._stop_event.is_set():
            now = time.monotonic()
            if self._diagnostics.is_due(now):
                self._diagnostics.report(now, self._diagnostics_context())
            self._calibration.handle_requests(self._pointer.px_per_norm)

            frame = self._tracker.read()
            if frame is None:
                self._stop_event.wait(self._frame_interval)
                continue
            if not self._camera_ready:
                self._camera_ready = True
                overlay_state.set(active=True)
                cursor_zoom.enlarge()
            self._on_frame(frame)
            self._process(frame, now)
            self._pace(now)

    def _process(self, frame: FrameResult, now: float) -> None:
        if self._yields_to_mouse(now):
            return
        if not frame.hands:
            self._handle_missing_hand(now)
            return
        self._frames_without_hand = 0
        self._hand_loss_alerted = False

        signals = read_signals(self._hand.follow(frame.hands, learn_bones=not self._calibration.is_active))
        palm_open, palm_just_closed = self._open_palm.update(signals)
        if palm_just_closed:
            self._pointer.reanchor()
            self._pointer.freeze_for_click()
            self._clicks.block_after_open_palm(now)
        scrolling = self._scroll.update(signals, palm_open=palm_open)
        self._diagnostics.record_signals(signals)

        applied = self._calibration.observe(signals, frame.brightness)
        if applied is not None:
            self._apply_calibration(applied)
        if not self._is_warmed_up():
            self._cursor.sync_last_set()
            return
        self._drive(signals, frame.capture_t, now, palm_open=palm_open, scrolling=scrolling)

    def _drive(self, signals: HandSignals, captured_at: float, now: float, *, palm_open: bool, scrolling: bool) -> None:
        if self._clicks.smooth(signals):
            self._pointer.freeze_before_click()
        point = self._filter.update(signals.tip, captured_at)
        if scrolling:
            self._scroll.turn_wheel(point[1])
        else:
            self._scroll.rest()
        self._pointer.count_down_freezes()

        pointing = signals.index_up and not scrolling and not palm_open
        self._diagnostics.record_tick(
            point,
            open_palm=palm_open,
            clutch=not (palm_open or pointing or scrolling or self._cursor.is_holding),
            scrolling=scrolling,
            before_click=self._pointer.frozen_before_click,
            click_freeze=self._pointer.frozen_by_click,
        )
        self._pointer.update(point, pointing=pointing)
        if self._clicks.update(signals, now):
            self._pointer.freeze_for_click()

    def _yields_to_mouse(self, now: float) -> bool:
        if self._cursor.physical_mouse_moved(PHYSICAL_MOUSE_THRESHOLD_PX):
            self._mouse_override_until = now + PHYSICAL_MOUSE_OVERRIDE_SECONDS
            self._diagnostics.record_mouse_override()
        if now >= self._mouse_override_until:
            return False
        self._start_over()
        self._cursor.sync_last_set()
        return True

    def _handle_missing_hand(self, now: float) -> None:
        """A hand missing for a few frames is a tracking glitch and changes
        nothing — with more patience during a drag, since a fist is harder
        to track."""
        self._frames_without_hand += 1
        self._cursor.sync_last_set()
        patience = FIST_LOST_GRACE_FRAMES if self._cursor.is_holding else HAND_LOST_COAST_FRAMES
        if self._frames_without_hand <= patience:
            return
        if self._frames_without_hand >= HAND_LOST_ALERT_FRAMES and not self._hand_loss_alerted:
            self._hand_loss_alerted = True
            cursor_zoom.pulse()
            if now - self._hand_loss_voiced_at > HAND_LOST_VOICE_COOLDOWN_S:
                self._hand_loss_voiced_at = now
                self._announce(t(msg.HAND_LOST, announcement_language()))
        self._start_over()
        self._frames_with_hand = max(0, self._frames_with_hand - 1)

    def _start_over(self) -> None:
        """The one place every "abandon the current gesture" path resets
        state, so that none of them can forget a part of it."""
        self._clicks.release()
        self._filter.reset()
        self._hand.reset()
        self._pointer.reset()
        self._scroll.reset()
        self._open_palm.reset()

    def _is_warmed_up(self) -> bool:
        self._frames_with_hand = min(self._frames_with_hand + 1, HAND_WARMUP_FRAMES + 2)
        if self._frames_with_hand < HAND_WARMUP_FRAMES:
            return False
        if not self._announced:
            self._announced = True
            self._announce(t(msg.TURNED_ON, announcement_language()))
        return True

    def _apply_calibration(self, applied: calibration.AppliedCalibration) -> None:
        self._clicks.closing_threshold = applied.click_gap_engage
        self._click_release = applied.click_gap_release
        self._pointer.deadzone_px = applied.deadzone_px
        self._filter.set_min_cutoff(applied.min_cutoff)
        if applied.zone_bounds is not None:
            self._pointer.bounds = applied.zone_bounds
        logger.info(
            "Gesture: calibration applied — zone %s click-gap %.2f/%.2f deadzone %dpx cutoff %.2f",
            tuple(round(bound, 2) for bound in self._pointer.bounds),
            applied.click_gap_engage,
            applied.click_gap_release,
            applied.deadzone_px,
            applied.min_cutoff,
        )

    def _diagnostics_context(self) -> DiagnosticsContext:
        return DiagnosticsContext(
            cursor_pos=self._cursor.current_pos(),
            screen_size=self._cursor.screen_size,
            max_step_px=self._pointer.max_step_px,
            bounds=self._pointer.bounds,
            bones_ready=self._hand.bones_ready,
            click_engage=self._clicks.closing_threshold,
            click_release=self._click_release,
        )

    def _pace(self, started_at: float) -> None:
        remaining = self._frame_interval - (time.monotonic() - started_at)
        if remaining > 0:
            self._stop_event.wait(remaining)
