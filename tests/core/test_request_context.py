from __future__ import annotations

import asyncio
import logging

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient

from core.main import app as real_app
from core.request_context import REQUEST_ID_HEADER, RequestIdMiddleware, current_request_id, request_scope


def _client() -> TestClient:
    app = FastAPI()

    @app.get("/id")
    async def read_id() -> dict[str, str | None]:
        return {"inline": current_request_id(), "thread": await asyncio.to_thread(current_request_id)}

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret detail")

    @app.get("/unavailable")
    async def unavailable() -> None:
        raise HTTPException(status_code=503, detail="занято")

    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(CORSMiddleware, allow_origins=["*"])
    return TestClient(app)


def test_each_request_gets_its_own_id_visible_to_the_handler() -> None:
    client = _client()
    first, second = client.get("/id"), client.get("/id")
    request_id = first.headers[REQUEST_ID_HEADER]
    assert first.json() == {"inline": request_id, "thread": request_id}
    assert second.headers[REQUEST_ID_HEADER] != request_id
    assert current_request_id() is None


def test_unhandled_error_is_logged_and_answered_with_its_code(caplog: pytest.LogCaptureFixture) -> None:
    response = _client().get("/boom", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 500
    assert response.headers[REQUEST_ID_HEADER] in response.json()["detail"]
    assert "secret detail" not in response.text
    assert response.headers["access-control-allow-origin"] == "*"
    record = next(record for record in caplog.records if record.name == "core.request_context")
    assert record.levelno == logging.ERROR and record.exc_info is not None
    assert record.getMessage() == "GET /boom failed"


def test_server_errors_raised_on_purpose_are_logged(caplog: pytest.LogCaptureFixture) -> None:
    assert _client().get("/unavailable").json() == {"detail": "занято"}
    assert "GET /unavailable answered 503" in caplog.messages


def test_scope_follows_asyncio_run_from_a_voice_command() -> None:
    async def read() -> str | None:
        return await asyncio.to_thread(current_request_id)

    with request_scope("voice") as request_id:
        assert asyncio.run(read()) == request_id
    assert request_id.startswith("voice-")


def test_the_real_app_returns_the_id() -> None:
    assert REQUEST_ID_HEADER in TestClient(real_app).get("/definitely-missing").headers
