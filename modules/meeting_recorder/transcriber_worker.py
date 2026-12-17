from __future__ import annotations

from collections.abc import Callable

from core.lifecycle.worker import PeriodicWorker
from core.logger import get_logger
from modules.meeting_recorder import service_layer
from modules.meeting_recorder.adapters import LocalFirstSummarizer, LocalWhisperMeetingTranscriber
from modules.meeting_recorder.ports import SummarizerPort, TranscriberPort
from modules.meeting_recorder.uow import MeetingRecordingUnitOfWork

logger = get_logger(__name__)


class RecordingTranscriber(PeriodicWorker):
    """Background poller: transcribes READY recordings and, on success,
    generates a summary (see service_layer.transcribe_next). Runs on its own
    thread/interval, separate from RecordingProcessor, since transcription
    is the slower of the two phases and shouldn't be blocked behind, or
    block, audio conversion of other recordings."""

    def __init__(
        self,
        interval_seconds: int = 3,
        uow_factory: Callable[[], MeetingRecordingUnitOfWork] = MeetingRecordingUnitOfWork,
        transcriber: TranscriberPort | None = None,
        summarizer: SummarizerPort | None = None,
    ) -> None:
        super().__init__("meeting-recording-transcriber", interval_seconds)
        self._uow_factory = uow_factory
        self._transcriber = transcriber or LocalWhisperMeetingTranscriber()
        self._summarizer = summarizer or LocalFirstSummarizer()

    def _tick(self) -> None:
        while not self._stop_event.is_set():
            recording = service_layer.transcribe_next(self._uow_factory, self._transcriber, self._summarizer)
            if recording is None:
                return
            logger.info(
                "Transcribed recording %s -> transcript_status=%s summary_status=%s",
                recording.id,
                recording.transcript_status.value,
                recording.summary_status.value,
            )
