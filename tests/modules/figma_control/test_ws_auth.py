from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient

import core.main as core_main
import modules.figma_control.ws_server as ws_server_module
from core.config import settings
from modules.figma_control import http_api
from modules.figma_control.ws_server import WEBSOCKET_PATH, FigmaWebSocketServer

_TOKEN = "figma-test-token"


class _HandshakeSocket:
    def __init__(self, query: dict[str, str], headers: dict[str, str] | None = None) -> None:
        self.query_params = query
        self.headers = headers or {}
        self.accepted = False
        self.closed_code: int | None = None

    async def accept(self) -> None:
        self.accepted = True

    async def close(self, code: int = 1000) -> None:
        self.closed_code = code

    async def send_text(self, data: str) -> None:
        return None

    async def receive_text(self) -> str:
        raise WebSocketDisconnect()


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> FigmaWebSocketServer:
    monkeypatch.setattr(ws_server_module, "settings", SimpleNamespace(bridge_token=_TOKEN))
    return FigmaWebSocketServer(timeout_seconds=0.1)


@pytest.mark.parametrize(
    "query",
    [
        {},
        {"token": ""},
        {"token": "wrong"},
        {"token": _TOKEN.upper()},
        {"token": _TOKEN[:-1]},
        {"token": _TOKEN + " "},
        {"token": " " + _TOKEN},
        {"api_token": _TOKEN},
    ],
)
def test_bad_or_missing_token_is_rejected_before_accept(server: FigmaWebSocketServer, query: dict[str, str]) -> None:
    socket = _HandshakeSocket(query)

    asyncio.run(server.handle_connection(socket))

    assert socket.accepted is False
    assert socket.closed_code == 4401
    assert server.is_plugin_connected is False


def test_rejected_handshake_does_not_replace_live_connection(server: FigmaWebSocketServer) -> None:
    async def _scenario() -> tuple[bool, int | None]:
        live_queue: asyncio.Queue[str] = asyncio.Queue()

        class _LiveSocket(_HandshakeSocket):
            async def receive_text(self) -> str:
                return await live_queue.get()

        live = _LiveSocket({"token": _TOKEN})
        task = asyncio.create_task(server.handle_connection(live))
        await asyncio.sleep(0)
        intruder = _HandshakeSocket({"token": "nope"})
        await server.handle_connection(intruder)
        still_connected = server.is_plugin_connected and live.closed_code is None
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        return still_connected, intruder.closed_code

    still_connected, intruder_code = asyncio.run(_scenario())

    assert still_connected is True
    assert intruder_code == 4401


def test_valid_token_is_accepted(server: FigmaWebSocketServer) -> None:
    socket = _HandshakeSocket({"token": _TOKEN}, {"origin": "null"})

    asyncio.run(server.handle_connection(socket))

    assert socket.accepted is True
    assert socket.closed_code is None


@pytest.mark.parametrize("origin", ["https://evil.example", "http://localhost:6666"])
def test_foreign_origin_is_rejected_even_with_valid_token(server: FigmaWebSocketServer, origin: str) -> None:
    socket = _HandshakeSocket({"token": _TOKEN}, {"origin": origin})

    asyncio.run(server.handle_connection(socket))

    assert socket.accepted is False
    assert socket.closed_code == 4403


@pytest.mark.parametrize("origin", ["https://www.figma.com", "https://figma.com", "null"])
def test_figma_origins_are_accepted(server: FigmaWebSocketServer, origin: str) -> None:
    socket = _HandshakeSocket({"token": _TOKEN}, {"origin": origin})

    asyncio.run(server.handle_connection(socket))

    assert socket.accepted is True


@pytest.fixture
def app_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(http_api, "figma_ws_server", FigmaWebSocketServer(timeout_seconds=0.1))
    return TestClient(core_main.app)


@pytest.mark.parametrize("suffix", ["", "?token=", "?token=definitely-wrong"])
def test_app_route_rejects_bad_token_with_4401(app_client: TestClient, suffix: str) -> None:
    with pytest.raises(WebSocketDisconnect) as excinfo:
        with app_client.websocket_connect(WEBSOCKET_PATH + suffix) as connection:
            connection.receive_text()

    assert excinfo.value.code == 4401
    assert http_api.figma_ws_server.is_plugin_connected is False


def test_app_route_accepts_valid_token(app_client: TestClient) -> None:
    with app_client.websocket_connect(f"{WEBSOCKET_PATH}?token={settings.bridge_token}"):
        assert http_api.figma_ws_server.is_plugin_connected is True

    assert http_api.figma_ws_server.is_plugin_connected is False
