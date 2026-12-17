from __future__ import annotations

import hmac
from collections.abc import Awaitable, Callable

from fastapi import Request
from fastapi.responses import JSONResponse, Response

from core.config import settings

_TOKEN_HEADER = "x-assistant-token"

_UNAUTHENTICATED_PATHS = {"/api/spotify/callback"}

_WORDPRESS_UPLOAD_PREFIX = "/api/wordpress/upload"


def _token_matches(presented: str | None, expected: str) -> bool:
    if not presented or not expected:
        return False
    return hmac.compare_digest(presented.encode("utf-8"), expected.encode("utf-8"))


def _request_token_allowed(path: str, presented: tuple[str | None, ...]) -> bool:
    if any(_token_matches(token, settings.api_token) for token in presented):
        return True
    is_wordpress_upload: bool = path == _WORDPRESS_UPLOAD_PREFIX or path.startswith(_WORDPRESS_UPLOAD_PREFIX + "/")
    return is_wordpress_upload and any(_token_matches(token, settings.wordpress_token) for token in presented)


async def require_api_token(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    """With LAN access enabled (see core/config.py's resolve_bind_host) every
    /api/* route — including dangerous=True commands like
    ui_action/messaging_reply, gated only by a two-step dispatch+confirm
    that any device on the LAN could otherwise complete itself — must prove
    it knows this machine's api_token first. OPTIONS is always let through
    unauthenticated so CORS preflight (which never carries custom headers)
    keeps working; the static frontend build below isn't under /api/ so the
    page itself always loads, it just can't call anything until the token
    is attached (see frontend/src/api/client.ts). _UNAUTHENTICATED_PATHS is
    a narrow, explicit exception list for the handful of routes (currently
    just Spotify's OAuth callback) that a third party redirects straight to
    and so can never carry our token. The WordPress plugin's own token is
    accepted only for /api/wordpress/upload*."""
    if (
        request.method != "OPTIONS"
        and request.url.path.startswith("/api/")
        and request.url.path not in _UNAUTHENTICATED_PATHS
    ):
        presented: tuple[str | None, ...] = (
            request.headers.get(_TOKEN_HEADER),
            request.query_params.get("token"),
        )
        if not _request_token_allowed(request.url.path, presented):
            return JSONResponse(status_code=401, content={"detail": "Missing or invalid API token."})
    response: Response = await call_next(request)
    return response
