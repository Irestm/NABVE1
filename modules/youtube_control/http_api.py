from __future__ import annotations

from fastapi import APIRouter, HTTPException

from core.models import YouTubeApiKeyRequest, YouTubeStatusResponse
from core.secret_store import SecretStoreUnavailableError, delete_secret, get_secret, store_secret
from modules.youtube_control import service_layer as youtube_service_layer

router = APIRouter()


def _youtube_status_response() -> YouTubeStatusResponse:
    quota = youtube_service_layer.quota_status()
    return YouTubeStatusResponse(
        key_configured=get_secret(youtube_service_layer.API_KEY_SECRET_NAME) is not None,
        units_used=quota.units_used,
        daily_limit=quota.daily_limit,
        remaining_searches=quota.remaining_searches,
        near_limit=quota.near_limit,
        exhausted=quota.exhausted,
    )


@router.get("/api/youtube/status", response_model=YouTubeStatusResponse)
async def get_youtube_status() -> YouTubeStatusResponse:
    return _youtube_status_response()


@router.post("/api/youtube/api_key", response_model=YouTubeStatusResponse)
async def save_youtube_api_key(request: YouTubeApiKeyRequest) -> YouTubeStatusResponse:
    try:
        store_secret(youtube_service_layer.API_KEY_SECRET_NAME, request.api_key)
    except SecretStoreUnavailableError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return _youtube_status_response()


@router.delete("/api/youtube/api_key", response_model=YouTubeStatusResponse)
async def delete_youtube_api_key() -> YouTubeStatusResponse:
    try:
        delete_secret(youtube_service_layer.API_KEY_SECRET_NAME)
    except SecretStoreUnavailableError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return _youtube_status_response()
