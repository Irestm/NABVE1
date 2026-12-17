from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from core.config import (
    LOOPBACK_BIND_HOST,
    read_lan_access_enabled,
    settings,
    write_lan_access_enabled,
)
from core.env import load_env

router = APIRouter(prefix="/api/network", tags=["network"])


class LanAccessState(BaseModel):
    enabled: bool
    active: bool
    restart_required: bool
    env_override: bool


class LanAccessUpdate(BaseModel):
    enabled: bool


def lan_access_active() -> bool:
    return settings.bind_host != LOOPBACK_BIND_HOST


def _state() -> LanAccessState:
    enabled: bool = read_lan_access_enabled()
    active: bool = lan_access_active()
    env_override: bool = load_env().bind_host is not None
    return LanAccessState(
        enabled=enabled,
        active=active,
        restart_required=not env_override and enabled != active,
        env_override=env_override,
    )


@router.get("/lan", response_model=LanAccessState)
async def get_lan_access() -> LanAccessState:
    return _state()


@router.put("/lan", response_model=LanAccessState)
async def set_lan_access(update: LanAccessUpdate) -> LanAccessState:
    write_lan_access_enabled(update.enabled)
    return _state()
