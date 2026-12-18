from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from core.voice.web_pipeline import InvalidAudioError, decode_uploaded_audio
from modules.voice_tuning import profile as profiles
from modules.voice_tuning.domain import MIN_SAMPLES
from modules.voice_tuning.service import Status, TuningError, get_tuning_service

router = APIRouter(prefix="/api/voice/tuning", tags=["voice-tuning"])

_MAX_UPLOAD_BYTES = 10 * 1024 * 1024


class MissedPhraseModel(BaseModel):
    phrase: str
    heard: str


class TuningOutcomeModel(BaseModel):
    before: int
    after: int
    use_hint: bool
    large_model: bool
    missed: list[MissedPhraseModel]


class TuningStateModel(BaseModel):
    profile: profiles.VoiceProfile
    status: Status
    outcome: TuningOutcomeModel | None
    min_samples: int


class TuningStartRequest(BaseModel):
    language: Literal["ru", "uk", "en"]


class TuningPhrasesModel(BaseModel):
    phrases: list[str]


class TuningSampleModel(BaseModel):
    heard: str
    correct: bool
    problem: Literal["quiet", "clipped"] | None


class TuningFinishRequest(BaseModel):
    try_large_model: bool = False


class PersonalWordsRequest(BaseModel):
    words: list[str] = Field(max_length=200)


def _state() -> TuningStateModel:
    service = get_tuning_service()
    outcome = service.outcome
    return TuningStateModel(
        profile=profiles.load(),
        status=service.status,
        outcome=TuningOutcomeModel.model_validate(outcome, from_attributes=True) if outcome is not None else None,
        min_samples=MIN_SAMPLES,
    )


def _conflict(exc: TuningError) -> HTTPException:
    return HTTPException(status_code=409, detail=str(exc))


@router.get("", response_model=TuningStateModel)
async def get_state() -> TuningStateModel:
    return _state()


@router.post("/start", response_model=TuningPhrasesModel)
async def start(request: TuningStartRequest) -> TuningPhrasesModel:
    try:
        return TuningPhrasesModel(phrases=list(get_tuning_service().start(request.language)))
    except TuningError as exc:
        raise _conflict(exc) from exc


@router.post("/cancel", response_model=TuningStateModel)
async def cancel() -> TuningStateModel:
    try:
        get_tuning_service().cancel()
    except TuningError as exc:
        raise _conflict(exc) from exc
    return _state()


@router.post("/samples", response_model=TuningSampleModel)
async def add_sample(audio: UploadFile = File(...), index: int = Form(...)) -> TuningSampleModel:
    data = await audio.read(_MAX_UPLOAD_BYTES + 1)
    if len(data) > _MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="The recording is too long.")
    try:
        samples = await asyncio.to_thread(decode_uploaded_audio, data, Path(audio.filename or "").suffix)
        result = await asyncio.to_thread(get_tuning_service().add_sample, index, samples)
    except InvalidAudioError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except TuningError as exc:
        raise _conflict(exc) from exc
    return TuningSampleModel.model_validate(result, from_attributes=True)


@router.post("/finish", response_model=TuningStateModel)
async def finish(request: TuningFinishRequest) -> TuningStateModel:
    try:
        get_tuning_service().finish(try_large_model=request.try_large_model)
    except TuningError as exc:
        raise _conflict(exc) from exc
    return _state()


@router.put("/words", response_model=TuningStateModel)
async def set_words(request: PersonalWordsRequest) -> TuningStateModel:
    await asyncio.to_thread(profiles.save_words, request.words)
    return _state()


@router.post("/reset", response_model=TuningStateModel)
async def reset() -> TuningStateModel:
    await asyncio.to_thread(profiles.reset)
    return _state()
