from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from core.request_types import CleanText, RowId
from modules.teleprompter import service
from modules.teleprompter.domain import ScriptNotFoundError, TeleprompterError
from modules.teleprompter.importer import MAX_FILE_BYTES, import_document
from modules.teleprompter.settings import PrompterSettings

router = APIRouter(prefix="/api/teleprompter", tags=["teleprompter"])

MAX_CONTENT_CHARS = 2_000_000


class ScriptSummaryModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    updated_at: str


class ScriptModel(ScriptSummaryModel):
    content: str


class ScriptRequest(BaseModel):
    title: CleanText = Field(max_length=200)
    content: CleanText = Field(max_length=MAX_CONTENT_CHARS)


class ImportedTextModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str
    content: str


class ScriptDeletedModel(BaseModel):
    deleted: bool = True


@contextmanager
def _http_errors() -> Iterator[None]:
    try:
        yield
    except ScriptNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TeleprompterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/scripts", response_model=list[ScriptSummaryModel])
async def list_scripts() -> list[ScriptSummaryModel]:
    return [ScriptSummaryModel.model_validate(item) for item in await asyncio.to_thread(service.list_scripts)]


@router.post("/scripts", response_model=ScriptModel)
async def create_script(request: ScriptRequest) -> ScriptModel:
    with _http_errors():
        return ScriptModel.model_validate(
            await asyncio.to_thread(service.create_script, request.title, request.content)
        )


@router.get("/scripts/{script_id}", response_model=ScriptModel)
async def get_script(script_id: RowId) -> ScriptModel:
    with _http_errors():
        return ScriptModel.model_validate(await asyncio.to_thread(service.get_script, script_id))


@router.put("/scripts/{script_id}", response_model=ScriptModel)
async def update_script(script_id: RowId, request: ScriptRequest) -> ScriptModel:
    with _http_errors():
        return ScriptModel.model_validate(
            await asyncio.to_thread(service.update_script, script_id, request.title, request.content)
        )


@router.delete("/scripts/{script_id}", response_model=ScriptDeletedModel)
async def delete_script(script_id: RowId) -> ScriptDeletedModel:
    with _http_errors():
        await asyncio.to_thread(service.delete_script, script_id)
    return ScriptDeletedModel()


@router.post("/import", response_model=ImportedTextModel)
async def import_file(file: UploadFile = File(...)) -> ImportedTextModel:
    data = await file.read(MAX_FILE_BYTES + 1)
    with _http_errors():
        return ImportedTextModel.model_validate(await asyncio.to_thread(import_document, file.filename or "", data))


@router.get("/settings", response_model=PrompterSettings)
async def get_settings() -> PrompterSettings:
    return await asyncio.to_thread(service.load_settings)


@router.put("/settings", response_model=PrompterSettings)
async def update_settings(settings: PrompterSettings) -> PrompterSettings:
    return await asyncio.to_thread(service.save_settings, settings)
