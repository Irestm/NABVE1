from __future__ import annotations

from fastapi import APIRouter, HTTPException

from core.models import AIBridgeStatus, ApiKeyRequest, ClaudeKeyStatusResponse, GeminiKeyStatusResponse
from core.secret_store import SecretStoreUnavailableError, delete_secret, get_secret, store_secret
from modules.ai_bridge import provider_auth
from modules.ai_bridge.providers import keys as provider_keys
from modules.ai_bridge.providers.experimental.provider_manager import get_provider_manager
from modules.ai_bridge.providers.gemini_api import GEMINI_RPD_LIMIT, GeminiApiProvider
from modules.ai_bridge.quota_tracker import quota_tracker

router = APIRouter()


@router.get("/api/ai_bridge/status", response_model=AIBridgeStatus)
async def get_ai_bridge_status() -> AIBridgeStatus:
    logged_in = await provider_auth.get_logged_in_map()
    return AIBridgeStatus(**get_provider_manager().status(), logged_in=logged_in)


def _gemini_key_status_response() -> GeminiKeyStatusResponse:
    return GeminiKeyStatusResponse(
        key_configured=get_secret(provider_keys.GEMINI_API_KEY_SECRET_NAME) is not None,
        requests_used_today=quota_tracker.daily_count(GeminiApiProvider.name),
        daily_limit=GEMINI_RPD_LIMIT,
    )


@router.get("/api/ai_bridge/gemini_api_key", response_model=GeminiKeyStatusResponse)
async def get_gemini_key_status() -> GeminiKeyStatusResponse:
    return _gemini_key_status_response()


@router.post("/api/ai_bridge/gemini_api_key", response_model=GeminiKeyStatusResponse)
async def save_gemini_api_key(request: ApiKeyRequest) -> GeminiKeyStatusResponse:
    try:
        store_secret(provider_keys.GEMINI_API_KEY_SECRET_NAME, request.api_key)
        provider_keys.invalidate(GeminiApiProvider.name)
    except SecretStoreUnavailableError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return _gemini_key_status_response()


@router.delete("/api/ai_bridge/gemini_api_key", response_model=GeminiKeyStatusResponse)
async def delete_gemini_api_key() -> GeminiKeyStatusResponse:
    try:
        delete_secret(provider_keys.GEMINI_API_KEY_SECRET_NAME)
        provider_keys.invalidate(GeminiApiProvider.name)
    except SecretStoreUnavailableError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return _gemini_key_status_response()


def _claude_key_status_response() -> ClaudeKeyStatusResponse:
    return ClaudeKeyStatusResponse(key_configured=get_secret(provider_keys.CLAUDE_API_KEY_SECRET_NAME) is not None)


@router.get("/api/ai_bridge/claude_api_key", response_model=ClaudeKeyStatusResponse)
async def get_claude_key_status() -> ClaudeKeyStatusResponse:
    return _claude_key_status_response()


@router.post("/api/ai_bridge/claude_api_key", response_model=ClaudeKeyStatusResponse)
async def save_claude_api_key(request: ApiKeyRequest) -> ClaudeKeyStatusResponse:
    try:
        store_secret(provider_keys.CLAUDE_API_KEY_SECRET_NAME, request.api_key)
        provider_keys.invalidate("anthropic_api")
    except SecretStoreUnavailableError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return _claude_key_status_response()


@router.delete("/api/ai_bridge/claude_api_key", response_model=ClaudeKeyStatusResponse)
async def delete_claude_api_key() -> ClaudeKeyStatusResponse:
    try:
        delete_secret(provider_keys.CLAUDE_API_KEY_SECRET_NAME)
        provider_keys.invalidate("anthropic_api")
    except SecretStoreUnavailableError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return _claude_key_status_response()
