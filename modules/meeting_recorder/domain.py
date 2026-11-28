from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path

RAW_FILENAME = "raw.webm"
AUDIO_FILENAME = "audio.ogg"
TRANSCRIPT_FILENAME = "transcript.txt"
SUMMARY_FILENAME = "summary.txt"

TRANSCRIPT_CHUNK_SECONDS = 600


class RecordingStatus(str, Enum):
    UPLOADING = "uploading"
    PROCESSING = "processing"
    READY = "ready"
    ERROR = "error"


class TranscriptStatus(str, Enum):
    PENDING = "pending"
    TRANSCRIBING = "transcribing"
    DONE = "done"
    ERROR = "error"


class SummaryStatus(str, Enum):
    PENDING = "pending"
    GENERATING = "generating"
    DONE = "done"
    ERROR = "error"
    SKIPPED = "skipped"


@dataclass
class Recording:
    """One meeting recording. `status` tracks the raw-upload -> converted
    audio lifecycle; `transcript_status` and `summary_status` are
    independent phases layered on top of a READY recording — a failure in
    either one never invalidates the saved, already-playable audio."""

    dir_path: str
    id: int | None = None
    created_at: datetime | None = None
    status: RecordingStatus = RecordingStatus.UPLOADING
    error: str | None = None
    duration_seconds: float | None = None
    size_bytes: int = 0
    mic_only: bool = False
    context_label: str | None = None
    transcript_status: TranscriptStatus = TranscriptStatus.PENDING
    transcript_progress: float = 0.0
    transcript_error: str | None = None
    summary_status: SummaryStatus = SummaryStatus.PENDING
    summary_error: str | None = None
    delete_requested: bool = False

    @property
    def raw_path(self) -> Path:
        return Path(self.dir_path) / RAW_FILENAME

    @property
    def audio_path(self) -> Path:
        return Path(self.dir_path) / AUDIO_FILENAME

    @property
    def transcript_path(self) -> Path:
        return Path(self.dir_path) / TRANSCRIPT_FILENAME

    @property
    def summary_path(self) -> Path:
        return Path(self.dir_path) / SUMMARY_FILENAME
