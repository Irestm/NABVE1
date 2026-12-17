from __future__ import annotations

from fastapi import APIRouter, HTTPException

from core.api.deps import ServicesDep
from core.config import detect_lan_ip, settings
from core.models import (
    GestureCalibrationState,
    ImageRequest,
    LanUrlResponse,
    ServiceHealthResponse,
    StatusResponse,
    UIVisibilityRequest,
)
from core.state import state_manager
from core.voice import module_context as voice_module_context
from modules.gesture_control.overlay_state import overlay_state as gesture_overlay_state
from modules.network_access import http_api as network_http_api

router = APIRouter()


@router.get("/api/status", response_model=StatusResponse)
async def get_status(background_services: ServicesDep) -> StatusResponse:
    calibration = gesture_overlay_state.calibration
    return StatusResponse(
        state=state_manager.state,
        detail=state_manager.detail,
        active_module_context=voice_module_context.current(),
        gesture_mode_active=gesture_overlay_state.active,
        gesture_calibration=(GestureCalibrationState(**vars(calibration)) if calibration is not None else None),
        services=[ServiceHealthResponse(**vars(health)) for health in background_services.health()],
    )


@router.get("/api/ui/visibility_request", response_model=UIVisibilityRequest)
async def get_ui_visibility_request() -> UIVisibilityRequest:
    return UIVisibilityRequest(action=state_manager.consume_ui_visibility_request())


@router.get("/api/ui/image_request", response_model=ImageRequest)
async def get_image_request() -> ImageRequest:
    return ImageRequest(svg=state_manager.consume_image_request())


@router.get("/api/lan_url", response_model=LanUrlResponse)
async def get_lan_url() -> LanUrlResponse:
    """The address a phone on the same Wi-Fi/LAN should open to use this
    machine as a thin client (see the QR code panel in the desktop UI).
    Carries ?token= so the page that loads from it can bootstrap
    frontend/src/api/client.ts's auth header from the URL — see
    require_api_token above; scanning the QR code is what "pairs" the
    phone, nothing else transfers the token to it."""
    if not network_http_api.lan_access_active():
        raise HTTPException(status_code=409, detail="Доступ из локальной сети выключен.")
    return LanUrlResponse(url=f"http://{detect_lan_ip()}:{settings.port}/?token={settings.api_token}")
