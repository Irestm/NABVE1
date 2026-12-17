from __future__ import annotations

import html

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from core.logger import get_logger
from core.models import SpotifyClientIdRequest, SpotifyLoginResponse, SpotifyStatusResponse
from core.secret_store import SecretStoreUnavailableError
from modules.spotify_control import oauth as spotify_oauth
from modules.spotify_control import token_store as spotify_token_store

logger = get_logger(__name__)
router = APIRouter()


def _spotify_status_response() -> SpotifyStatusResponse:
    return SpotifyStatusResponse(
        client_id_configured=spotify_token_store.get_client_id() is not None,
        connected=spotify_token_store.is_connected(),
        redirect_uri=spotify_oauth.redirect_uri(),
    )


@router.get("/api/spotify/status", response_model=SpotifyStatusResponse)
async def get_spotify_status() -> SpotifyStatusResponse:
    return _spotify_status_response()


@router.post("/api/spotify/client_id", response_model=SpotifyStatusResponse)
async def save_spotify_client_id(request: SpotifyClientIdRequest) -> SpotifyStatusResponse:
    try:
        spotify_token_store.store_client_id(request.client_id)
    except SecretStoreUnavailableError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return _spotify_status_response()


@router.post("/api/spotify/login", response_model=SpotifyLoginResponse)
async def start_spotify_login() -> SpotifyLoginResponse:
    client_id = spotify_token_store.get_client_id()
    if not client_id:
        raise HTTPException(status_code=400, detail="Сначала укажите Spotify Client ID.")
    return SpotifyLoginResponse(authorize_url=spotify_oauth.start_login(client_id))


@router.delete("/api/spotify/connection", response_model=SpotifyStatusResponse)
async def disconnect_spotify() -> SpotifyStatusResponse:
    try:
        spotify_token_store.disconnect()
    except SecretStoreUnavailableError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return _spotify_status_response()


@router.get("/api/spotify/callback")
async def spotify_oauth_callback(request: Request) -> HTMLResponse:
    error = request.query_params.get("error")
    if error:
        return HTMLResponse(f"<p>Spotify отказал в авторизации: {html.escape(error)}. Можно закрыть эту вкладку.</p>")

    code = request.query_params.get("code")
    state = request.query_params.get("state")
    if not code or not state:
        return HTMLResponse("<p>Некорректный ответ от Spotify. Можно закрыть эту вкладку.</p>", status_code=400)

    code_verifier = spotify_oauth.consume_pending_login(state)
    if code_verifier is None:
        return HTMLResponse(
            "<p>Эта ссылка авторизации устарела или уже была использована. "
            "Вернитесь в настройки и нажмите «Войти» ещё раз.</p>",
            status_code=400,
        )

    client_id = spotify_token_store.get_client_id()
    if not client_id:
        return HTMLResponse("<p>Spotify Client ID не найден. Можно закрыть эту вкладку.</p>", status_code=400)

    try:
        payload = await spotify_oauth.exchange_code(code, code_verifier, client_id)
    except spotify_oauth.SpotifyOAuthError as exc:
        logger.exception("Spotify OAuth code exchange failed")
        return HTMLResponse(
            f"<p>Не удалось завершить авторизацию: {html.escape(str(exc))}. Можно закрыть эту вкладку.</p>"
        )

    spotify_token_store.store_refresh_token(payload["refresh_token"])
    return HTMLResponse("<p>Spotify подключён. Можно закрыть эту вкладку и вернуться в NABVE.</p>")
