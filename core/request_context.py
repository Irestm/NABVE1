from __future__ import annotations

import logging
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger(__name__)

REQUEST_ID_HEADER = "X-Request-ID"
_current: ContextVar[str | None] = ContextVar("request_id", default=None)


def current_request_id() -> str | None:
    return _current.get()


@contextmanager
def request_scope(source: str) -> Iterator[str]:
    """Marks everything logged inside as one unit of work: an HTTP request
    or a voice command. Follows asyncio.run and asyncio.to_thread, but not
    threads started by hand."""
    request_id = f"{source}-{uuid.uuid4().hex[:8]}"
    token = _current.set(request_id)
    try:
        yield request_id
    finally:
        _current.reset(token)


class RequestIdMiddleware:
    """Gives every HTTP request an id, returns it in a header and logs the
    failed ones. An unhandled error is answered with that id, so the code the
    user sees leads straight to the traceback."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        with request_scope("http") as request_id:
            started = False

            async def send_with_id(message: Message) -> None:
                nonlocal started
                if message["type"] == "http.response.start":
                    started = True
                    message["headers"] = [
                        *message.get("headers", []),
                        (REQUEST_ID_HEADER.lower().encode("ascii"), request_id.encode("ascii")),
                    ]
                    if message["status"] >= 500:
                        logger.warning("%s %s answered %d", scope["method"], scope["path"], message["status"])
                await send(message)

            try:
                await self._app(scope, receive, send_with_id)
            except Exception:
                logger.exception("%s %s failed", scope["method"], scope["path"])
                if started:
                    raise
                response = JSONResponse(
                    status_code=500, content={"detail": f"Внутренняя ошибка. Код для отчёта: {request_id}"}
                )
                await response(scope, receive, send_with_id)
