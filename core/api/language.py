from __future__ import annotations

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from core.i18n import LANGUAGES, language_scope

LANGUAGE_HEADER = "X-Assistant-Language"


class InterfaceLanguageMiddleware:
    """Answers a button press in the language of the interface. A request
    without the header (the phone page of an old build, the WordPress plugin)
    keeps the default one. Voice and typed commands set their own scope, so a
    conversation still follows the language it is held in."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        language = Headers(scope=scope).get(LANGUAGE_HEADER) if scope["type"] == "http" else None
        if language not in LANGUAGES:
            await self._app(scope, receive, send)
            return
        with language_scope(language):
            await self._app(scope, receive, send)
