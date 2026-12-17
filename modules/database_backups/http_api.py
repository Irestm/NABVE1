from __future__ import annotations

import asyncio
import sqlite3
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from core.lifecycle.shutdown import is_supervised, request_process_restart
from core.logger import get_logger
from core.migrations import BackupKind
from modules.database_backups import service
from modules.database_backups.service import RestoreResult

logger = get_logger(__name__)

router = APIRouter(prefix="/api/backups", tags=["backups"])

RESTART_DELAY_SECONDS = 0.5


class BackupModel(BaseModel):
    name: str
    database: str
    created_at: datetime
    size_bytes: int
    kind: BackupKind


class BackupsOverview(BaseModel):
    backups: list[BackupModel]
    last_restore: RestoreResult | None


class RestoreRequest(BaseModel):
    name: str


class RestoreAccepted(BaseModel):
    restore_id: str
    restarting: bool


def _overview() -> BackupsOverview:
    return BackupsOverview(
        backups=[
            BackupModel(
                name=backup.path.name,
                database=backup.database,
                created_at=backup.created_at.astimezone(),
                size_bytes=backup.size_bytes,
                kind=backup.kind,
            )
            for backup in service.restorable_backups()
        ],
        last_restore=service.last_restore(),
    )


@router.get("", response_model=BackupsOverview)
async def get_backups() -> BackupsOverview:
    return await asyncio.to_thread(_overview)


@router.post("", response_model=BackupsOverview, status_code=201)
async def create_backups() -> BackupsOverview:
    try:
        await asyncio.to_thread(service.create_manual_backups)
    except (sqlite3.Error, OSError) as error:
        logger.exception("Could not create a backup")
        raise HTTPException(status_code=500, detail=f"Не удалось создать копию: {error}") from error
    return await asyncio.to_thread(_overview)


@router.post("/restore", response_model=RestoreAccepted, status_code=202)
async def restore(request: RestoreRequest) -> RestoreAccepted:
    """The answer leaves before the process stops. Without the watchdog the
    restore waits for the user to restart the assistant."""
    try:
        restore_id = await asyncio.to_thread(service.request_restore, request.name)
    except service.BackupNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except service.BackupDamagedError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    restarting = is_supervised()
    if restarting:
        asyncio.get_running_loop().call_later(RESTART_DELAY_SECONDS, request_process_restart)
    return RestoreAccepted(restore_id=restore_id, restarting=restarting)
