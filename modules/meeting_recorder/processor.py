from __future__ import annotations

from collections.abc import Callable

from core.config import settings
from core.lifecycle.worker import PeriodicWorker
from core.logger import get_logger
from modules.meeting_recorder import service_layer
from modules.meeting_recorder.adapters import LocalAudioConverter
from modules.meeting_recorder.ports import AudioConverterPort
from modules.meeting_recorder.uow import MeetingRecordingUnitOfWork

logger = get_logger(__name__)


class RecordingProcessor(PeriodicWorker):
    """Background poller: converts PROCESSING recordings to the final
    Opus/OGG file and independently validates their duration (see
    service_layer.process_next). Owns only the polling thread — same shape
    as modules.calendar.notifier.ReminderChecker /
    modules.plugin_agent.promotion_worker.GapPromotionWorker."""

    def __init__(
        self,
        interval_seconds: int = 2,
        uow_factory: Callable[[], MeetingRecordingUnitOfWork] = MeetingRecordingUnitOfWork,
        converter: AudioConverterPort | None = None,
    ) -> None:
        super().__init__("meeting-recording-processor", interval_seconds)
        self._uow_factory = uow_factory
        self._converter = converter or LocalAudioConverter()

    def _tick(self) -> None:
        while not self._stop_event.is_set():
            recording = service_layer.process_next(
                self._uow_factory,
                self._converter,
                settings.meeting_recording_max_duration_seconds,
            )
            if recording is None:
                return
            logger.info("Processed recording %s -> status=%s", recording.id, recording.status.value)
