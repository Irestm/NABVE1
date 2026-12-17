from __future__ import annotations

import asyncio

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from core.api.deps import DispatcherDep, VoiceLoopDep
from core.logger import get_logger
from core.models import (
    SelectVoiceRequest,
    SpeakRequest,
    SpeakResponse,
    TextQueryRequest,
    TranscribeResponse,
    VoiceLoopSignalResult,
    VoiceLoopStatus,
    VoiceOption,
    VoiceOptionsResponse,
    VoiceQueryResponse,
)
from core.voice import web_pipeline

logger = get_logger(__name__)
router = APIRouter()


@router.get("/api/voice/status", response_model=VoiceLoopStatus)
async def get_voice_status(voice_loop: VoiceLoopDep) -> VoiceLoopStatus:
    return VoiceLoopStatus(running=voice_loop.is_running)


@router.post("/api/voice/start", response_model=VoiceLoopStatus)
async def start_voice(voice_loop: VoiceLoopDep) -> VoiceLoopStatus:
    voice_loop.start()
    return VoiceLoopStatus(running=voice_loop.is_running)


@router.post("/api/voice/stop", response_model=VoiceLoopStatus)
async def stop_voice(voice_loop: VoiceLoopDep) -> VoiceLoopStatus:
    await asyncio.to_thread(voice_loop.stop)
    return VoiceLoopStatus(running=voice_loop.is_running)


@router.post("/api/voice/trigger", response_model=VoiceLoopSignalResult)
async def trigger_voice(voice_loop: VoiceLoopDep) -> VoiceLoopSignalResult:
    """Emulates the wake phrase without it being spoken — the Electron
    "Начать разговор" button drives this same always-on backend loop/mic
    instead of opening a second one in the browser (see
    VoiceAssistantLoop.request_manual_wake). Unlike /api/voice/start, this
    never starts the loop itself; `accepted=False` means it wasn't
    running to receive the trigger."""
    return VoiceLoopSignalResult(accepted=voice_loop.request_manual_wake())


@router.post("/api/voice/pause", response_model=VoiceLoopSignalResult)
async def pause_voice(voice_loop: VoiceLoopDep) -> VoiceLoopSignalResult:
    """Emulates the configured stop word — the Electron "Завершить
    разговор" button pauses this same loop the way saying the stop word
    would, instead of the full /api/voice/stop teardown (see
    VoiceAssistantLoop.request_pause)."""
    return VoiceLoopSignalResult(accepted=voice_loop.request_pause())


@router.post("/api/voice/query", response_model=VoiceQueryResponse)
async def voice_query(
    dispatcher: DispatcherDep, audio: UploadFile = File(...), language: str | None = Form(None)
) -> VoiceQueryResponse:
    """Thin-client voice endpoint: a phone/browser records audio with
    MediaRecorder and posts the blob here. All processing (STT, intent
    resolution, command dispatch, TTS) runs on this machine — see
    core/voice/web_pipeline.py — the client only records and plays back.

    `language`, if the client sends it (from a UI language toggle), pins
    Whisper decoding to that language instead of relying on autodetect."""
    data = await audio.read()
    try:
        result = await web_pipeline.process_voice_query(dispatcher, data, audio.filename or "audio.webm", language)
    except web_pipeline.InvalidAudioError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        logger.exception("Unhandled error processing /api/voice/query")
        raise HTTPException(status_code=500, detail="Internal error while processing the voice query.") from None
    return VoiceQueryResponse(
        transcribed_text=result.transcribed_text,
        reply_text=result.reply_text,
        language=result.language,
        audio_wav_base64=result.audio_wav_base64,
        status=result.status,
        token=result.token,
    )


@router.post("/api/voice/transcribe", response_model=TranscribeResponse)
async def voice_transcribe(audio: UploadFile = File(...), language: str | None = Form(None)) -> TranscribeResponse:
    """Transcription only — no intent resolution or command dispatch, unlike
    /api/voice/query above. For one-shot mic-to-field voice input (see
    frontend/src/hooks/useOneShotVoiceInput.ts): dictating an instruction
    into a text field must never risk running it as a command."""
    data = await audio.read()
    try:
        text = await web_pipeline.transcribe_uploaded_audio(data, audio.filename or "audio.webm", language)
    except web_pipeline.InvalidAudioError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        logger.exception("Unhandled error processing /api/voice/transcribe")
        raise HTTPException(status_code=500, detail="Internal error while transcribing audio.") from None
    return TranscribeResponse(text=text)


@router.post("/api/voice/confirm", response_model=VoiceQueryResponse)
async def voice_confirm(
    dispatcher: DispatcherDep, audio: UploadFile = File(...), token: str = Form(...), language: str | None = Form(None)
) -> VoiceQueryResponse:
    """Voice counterpart of POST /api/command/confirm: the thin-client
    conversation loop records the user's spoken yes/no answer to a
    confirmation_required reply and posts it here (with that reply's token)
    instead of to /api/voice/query, which would otherwise try to interpret a
    bare "да" as a brand new command and fail to understand it — see
    core/voice/web_pipeline.py.process_voice_confirmation."""
    data = await audio.read()
    try:
        result = await web_pipeline.process_voice_confirmation(
            dispatcher, data, audio.filename or "audio.webm", token, language
        )
    except web_pipeline.InvalidAudioError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        logger.exception("Unhandled error processing /api/voice/confirm")
        raise HTTPException(status_code=500, detail="Internal error while processing the voice confirmation.") from None
    return VoiceQueryResponse(
        transcribed_text=result.transcribed_text,
        reply_text=result.reply_text,
        language=result.language,
        audio_wav_base64=result.audio_wav_base64,
        status=result.status,
        token=result.token,
    )


@router.post("/api/voice/text_query", response_model=VoiceQueryResponse)
async def text_query(dispatcher: DispatcherDep, request: TextQueryRequest) -> VoiceQueryResponse:
    """Keyboard counterpart of /api/voice/query for the desktop UI's typed
    text input: same interpret/dispatch pipeline, no microphone or speech
    synthesis involved — see core/voice/web_pipeline.py.process_text_query."""
    try:
        result = await web_pipeline.process_text_query(dispatcher, request.text, request.language)
    except Exception:
        logger.exception("Unhandled error processing /api/voice/text_query")
        raise HTTPException(status_code=500, detail="Internal error while processing the text query.") from None
    return VoiceQueryResponse(
        transcribed_text=result.transcribed_text,
        reply_text=result.reply_text,
        language=result.language,
        audio_wav_base64=result.audio_wav_base64,
        status=result.status,
        token=result.token,
    )


@router.post("/api/voice/speak", response_model=SpeakResponse)
async def voice_speak(request: SpeakRequest) -> SpeakResponse:
    """Synthesizes arbitrary text to speech, e.g. so a phone client can hear
    the result of a confirm/cancel action taken via POST /api/command/confirm
    (which itself returns text only), or to preview a voice (request.speaker)
    without changing the persisted default."""
    audio_b64 = await asyncio.to_thread(web_pipeline.synthesize_speech, request.text, request.language, request.speaker)
    return SpeakResponse(audio_wav_base64=audio_b64)


@router.get("/api/voice/voices", response_model=VoiceOptionsResponse)
async def get_voice_options() -> VoiceOptionsResponse:
    voices, selected = web_pipeline.list_voices()
    return VoiceOptionsResponse(voices=[VoiceOption.model_validate(voice) for voice in voices], selected=selected)


@router.post("/api/voice/voices/select", response_model=VoiceOptionsResponse)
async def select_voice_option(request: SelectVoiceRequest) -> VoiceOptionsResponse:
    try:
        web_pipeline.select_voice(request.speaker)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    voices, selected = web_pipeline.list_voices()
    return VoiceOptionsResponse(voices=[VoiceOption.model_validate(voice) for voice in voices], selected=selected)
