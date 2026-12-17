from __future__ import annotations

import asyncio
import queue
import threading

from core.i18n import announcement_language, t
from core.logger import get_logger
from core.message_bus import MessageBus, message_bus
from modules.gesture_control import messages as msg
from modules.gesture_control.calibration_run import CalibrationRequests
from modules.gesture_control.cursor_controller import CursorController
from modules.gesture_control.cursor_zoom import cursor_zoom
from modules.gesture_control.events import GestureAnnouncement
from modules.gesture_control.hand_tracker import CameraUnavailable, FrameResult, HandTracker, Landmarks
from modules.gesture_control.overlay_state import overlay_state
from modules.gesture_control.worker import GestureWorker

logger = get_logger(__name__)

_STOP_JOIN_TIMEOUT_S = 8.0


class GestureController:
    """Owns the whole opt-in gesture mode: one background thread running
    GestureWorker, its spoken feedback and the camera preview. Completely
    independent of core/voice/pipeline.py — voice commands keep working
    while this is on (that's the point, vs discussion_mode). Nothing runs
    until start()."""

    def __init__(self, bus: MessageBus = message_bus) -> None:
        self._bus = bus
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._announce_q: queue.Queue[str] = queue.Queue()
        self._announce_lock = threading.Lock()
        self._announce_thread: threading.Thread | None = None
        self._worker_done = threading.Event()
        self._calibration_requests = CalibrationRequests()
        self._last_error: str | None = None
        self._preview_enabled = False
        self._preview_lock = threading.Lock()
        self._preview_source: tuple[object, list[Landmarks]] | None = None

    def is_active(self) -> bool:
        thread = self._thread
        return thread is not None and thread.is_alive() and not self._worker_done.is_set()

    def last_error(self) -> str | None:
        return self._last_error

    def set_preview_enabled(self, enabled: bool) -> None:
        self._preview_enabled = bool(enabled)
        if not enabled:
            with self._preview_lock:
                self._preview_source = None

    def render_preview_jpeg(self) -> bytes | None:
        if not self._preview_enabled:
            return None
        with self._preview_lock:
            source = self._preview_source
        if source is None:
            return None
        from modules.gesture_control import preview

        return preview.render_jpeg(source[0], source[1])

    def start(self) -> bool:
        with self._lock:
            if self.is_active():
                return False
            cursor_zoom.recover_if_stale()
            self._stop_event.clear()
            self._worker_done.clear()
            self._calibration_requests.clear()
            self._last_error = None
            self._thread = threading.Thread(target=self._run, name="gesture-worker", daemon=True)
            self._thread.start()
        return True

    def stop(self) -> bool:
        with self._lock:
            thread = self._thread
            if thread is None or not thread.is_alive():
                self._thread = None
                overlay_state.set(active=False)
                cursor_zoom.restore()
                return False
            self._stop_event.set()
        thread.join(timeout=_STOP_JOIN_TIMEOUT_S)
        if thread.is_alive():
            logger.warning(
                "Gesture worker did not stop within %.0fs — keeping the handle so a "
                "restart can't spawn a second worker over it",
                _STOP_JOIN_TIMEOUT_S,
            )
            self._last_error = t(msg.STOP_TIMED_OUT, announcement_language())
            cursor_zoom.restore()
            return False
        with self._lock:
            self._thread = None
        overlay_state.set(active=False)
        return True

    def request_recalibration(self) -> bool:
        if not self.is_active():
            return False
        self._calibration_requests.start.set()
        return True

    def cancel_calibration(self) -> bool:
        if not self.is_active():
            return False
        self._calibration_requests.cancel.set()
        return True

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Called once at backend startup so announce can hand spoken
        feedback to the running app loop instead of spinning its own."""
        self._loop = loop

    def announce(self, message: str) -> None:
        """Enqueue spoken feedback and return immediately — the worker loop
        must never block for the length of a TTS utterance. A lazily-started
        daemon drains the queue one message at a time (so prompts don't
        overlap) and publishes each onto the bound app loop."""
        with self._announce_lock:
            if self._announce_thread is None or not self._announce_thread.is_alive():
                self._announce_thread = threading.Thread(
                    target=self._announce_pump, name="gesture-announce", daemon=True
                )
                self._announce_thread.start()
        self._announce_q.put(message)

    def _announce_pump(self) -> None:
        while True:
            message = self._announce_q.get()
            event = GestureAnnouncement(message=message)
            loop = self._loop
            try:
                if loop is not None and loop.is_running():
                    future = asyncio.run_coroutine_threadsafe(self._bus.publish(event), loop)
                    future.result(timeout=30)
                else:
                    asyncio.run(self._bus.publish(event))
            except Exception:
                logger.exception("Failed to publish GestureAnnouncement")

    def _keep_preview_frame(self, frame: FrameResult) -> None:
        if self._preview_enabled:
            with self._preview_lock:
                self._preview_source = (frame.frame, [list(hand) for hand in frame.hands])

    def _run(self) -> None:
        try:
            tracker = HandTracker()
            tracker.open()
            cursor = CursorController()
        except Exception as exc:
            logger.exception("Gesture worker failed to start")
            self._last_error = str(exc)
            self.announce(t(msg.DID_NOT_START, announcement_language(), error=exc))
            overlay_state.set(active=False)
            self._worker_done.set()
            return

        try:
            GestureWorker(
                tracker,
                cursor,
                stop_event=self._stop_event,
                calibration_requests=self._calibration_requests,
                announce=self.announce,
                on_frame=self._keep_preview_frame,
            ).run()
        except CameraUnavailable as exc:
            logger.warning("Gesture worker stopping: %s", exc)
            self._last_error = str(exc)
            self.announce(t(msg.STOPPED, announcement_language(), error=exc))
        except Exception:
            logger.exception("Gesture worker loop crashed")
            self.announce(t(msg.CRASHED, announcement_language()))
        finally:
            self._clean_up(tracker, cursor)
            self._worker_done.set()

    def _clean_up(self, tracker: HandTracker, cursor: CursorController) -> None:
        for step in (cursor.release, tracker.close, cursor_zoom.restore, lambda: overlay_state.set(active=False)):
            try:
                step()
            except Exception:
                logger.exception("Gesture worker cleanup step failed")
        with self._preview_lock:
            self._preview_source = None


gesture_controller = GestureController()
