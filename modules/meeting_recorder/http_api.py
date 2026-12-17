from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from core.config import settings
from core.models import (
    MeetingRecordingChunkResponse,
    MeetingRecordingCreateRequest,
    MeetingRecordingCreateResponse,
    MeetingRecordingDeleteResponse,
    MeetingRecordingFinishRequest,
    MeetingRecordingResponse,
    MeetingSummaryResponse,
    MeetingTranscriptResponse,
    RecordingStatus,
    SummaryStatus,
    TranscriptStatus,
)
from modules.meeting_recorder import service_layer as meeting_service_layer
from modules.meeting_recorder.domain import Recording as MeetingRecording
from modules.meeting_recorder.domain import RecordingStatus as MeetingRecordingStatus
from modules.meeting_recorder.domain import SummaryStatus as MeetingSummaryStatus
from modules.meeting_recorder.domain import TranscriptStatus as MeetingTranscriptStatus
from modules.meeting_recorder.uow import MeetingRecordingUnitOfWork

router = APIRouter()


def _meeting_recording_response(recording: MeetingRecording) -> MeetingRecordingResponse:
    assert recording.id is not None
    assert recording.created_at is not None
    return MeetingRecordingResponse(
        id=recording.id,
        created_at=recording.created_at.isoformat(),
        status=RecordingStatus(recording.status.value),
        error=recording.error,
        duration_seconds=recording.duration_seconds,
        size_bytes=recording.size_bytes,
        mic_only=recording.mic_only,
        context_label=recording.context_label,
        transcript_status=TranscriptStatus(recording.transcript_status.value),
        transcript_progress=recording.transcript_progress,
        transcript_error=recording.transcript_error,
        summary_status=SummaryStatus(recording.summary_status.value),
        summary_error=recording.summary_error,
    )


@router.post("/api/meetings/recordings", response_model=MeetingRecordingCreateResponse)
async def create_meeting_recording(
    request: MeetingRecordingCreateRequest,
) -> MeetingRecordingCreateResponse:
    """Starts a new meeting recording: allocates a row + storage directory
    and returns its id, which the client then streams audio chunks to via
    POST .../chunk. Does not accept audio itself — see that endpoint."""
    recording = await asyncio.to_thread(
        meeting_service_layer.create_recording, MeetingRecordingUnitOfWork(), request.context_label
    )
    assert recording.id is not None
    return MeetingRecordingCreateResponse(id=recording.id)


@router.post("/api/meetings/recordings/{recording_id}/chunk", response_model=MeetingRecordingChunkResponse)
async def append_meeting_recording_chunk(recording_id: int, request: Request) -> MeetingRecordingChunkResponse:
    """Appends one raw audio chunk (the request body, sent as
    application/octet-stream — MediaRecorder's periodic `ondataavailable`
    blob, not a JSON envelope) to the recording's raw file. Streaming
    upload: the client is expected to call this repeatedly through a single
    recording rather than sending the whole file at once."""
    buffer = bytearray()
    async for part in request.stream():
        buffer += part
        if len(buffer) > settings.meeting_recording_max_size_bytes:
            raise HTTPException(status_code=413, detail="Uploaded chunk is too large.")
    data = bytes(buffer)
    try:
        size_bytes = await asyncio.to_thread(
            meeting_service_layer.append_chunk, MeetingRecordingUnitOfWork(), recording_id, data
        )
    except meeting_service_layer.RecordingSizeLimitExceeded as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return MeetingRecordingChunkResponse(size_bytes=size_bytes)


@router.post("/api/meetings/recordings/{recording_id}/finish", response_model=MeetingRecordingResponse)
async def finish_meeting_recording(
    recording_id: int, request: MeetingRecordingFinishRequest
) -> MeetingRecordingResponse:
    """Signals the end of streaming for this recording and hands it off to
    the background processor (conversion + independent duration/size
    validation — see modules.meeting_recorder.processor)."""
    try:
        recording = await asyncio.to_thread(
            meeting_service_layer.finish_recording,
            MeetingRecordingUnitOfWork(),
            recording_id,
            request.mic_only,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _meeting_recording_response(recording)


@router.get("/api/meetings/recordings", response_model=list[MeetingRecordingResponse])
async def list_meeting_recordings() -> list[MeetingRecordingResponse]:
    recordings = await asyncio.to_thread(meeting_service_layer.list_recordings, MeetingRecordingUnitOfWork())
    return [_meeting_recording_response(recording) for recording in recordings]


@router.get("/api/meetings/recordings/{recording_id}", response_model=MeetingRecordingResponse)
async def get_meeting_recording(recording_id: int) -> MeetingRecordingResponse:
    """Polled by the client while a recording is PROCESSING/transcribing to
    learn about progress/completion/errors on both background phases."""
    recording = await asyncio.to_thread(meeting_service_layer.get_recording, MeetingRecordingUnitOfWork(), recording_id)
    if recording is None:
        raise HTTPException(status_code=404, detail="Recording not found")
    return _meeting_recording_response(recording)


@router.get("/api/meetings/recordings/{recording_id}/audio")
async def get_meeting_recording_audio(recording_id: int) -> FileResponse:
    recording = await asyncio.to_thread(meeting_service_layer.get_recording, MeetingRecordingUnitOfWork(), recording_id)
    if recording is None or recording.status != MeetingRecordingStatus.READY or not recording.audio_path.is_file():
        raise HTTPException(status_code=404, detail="Recording audio not available")
    return FileResponse(recording.audio_path, media_type="audio/ogg")


@router.get("/api/meetings/recordings/{recording_id}/transcript", response_model=MeetingTranscriptResponse)
async def get_meeting_recording_transcript(recording_id: int) -> MeetingTranscriptResponse:
    recording = await asyncio.to_thread(meeting_service_layer.get_recording, MeetingRecordingUnitOfWork(), recording_id)
    if recording is None or recording.transcript_status != MeetingTranscriptStatus.DONE:
        raise HTTPException(status_code=404, detail="Transcript not available")
    text = await asyncio.to_thread(recording.transcript_path.read_text, "utf-8")
    return MeetingTranscriptResponse(text=text)


@router.get("/api/meetings/recordings/{recording_id}/summary", response_model=MeetingSummaryResponse)
async def get_meeting_recording_summary(recording_id: int) -> MeetingSummaryResponse:
    recording = await asyncio.to_thread(meeting_service_layer.get_recording, MeetingRecordingUnitOfWork(), recording_id)
    if recording is None or recording.summary_status != MeetingSummaryStatus.DONE:
        raise HTTPException(status_code=404, detail="Summary not available")
    text = await asyncio.to_thread(recording.summary_path.read_text, "utf-8")
    return MeetingSummaryResponse(text=text)


@router.delete("/api/meetings/recordings/{recording_id}", response_model=MeetingRecordingDeleteResponse)
async def delete_meeting_recording(recording_id: int) -> MeetingRecordingDeleteResponse:
    """If the recording's background job (processor or
    transcriber/summarizer) is still running, the delete is flagged rather
    than performed immediately (`pending=True`) — see
    modules.meeting_recorder.service_layer.request_delete for the race this
    avoids."""
    deleted, pending = await asyncio.to_thread(
        meeting_service_layer.request_delete, MeetingRecordingUnitOfWork(), recording_id
    )
    if not deleted and not pending:
        raise HTTPException(status_code=404, detail="Recording not found")
    return MeetingRecordingDeleteResponse(deleted=deleted, pending=pending)
