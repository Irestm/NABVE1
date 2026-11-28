from __future__ import annotations

import importlib
import io
import json
import sys
from collections.abc import Iterator
from email.message import Message
from types import ModuleType
from typing import Any
from unittest.mock import MagicMock

import pytest

_ADDON_MODULES = ("blender_addon", "blender_addon.server", "blender_addon.handlers")
_TOKEN = "test-bridge-token"
_VALID_HEADERS: dict[str, str] = {
    "Host": "127.0.0.1:8766",
    "X-Bridge-Token": _TOKEN,
    "Content-Type": "application/json",
}


class _FakeServer:
    server_address: tuple[str, int] = ("127.0.0.1", 8766)


@pytest.fixture
def addon_server(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    for name in _ADDON_MODULES:
        if name in sys.modules:
            monkeypatch.delitem(sys.modules, name)
    monkeypatch.setitem(sys.modules, "bpy", MagicMock(name="bpy"))
    module = importlib.import_module("blender_addon.server")
    monkeypatch.setattr(module, "_bridge_token", _TOKEN)
    yield module
    for name in _ADDON_MODULES:
        sys.modules.pop(name, None)


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def __call__(self, action: str, params: dict[str, Any]) -> tuple[str, str, Any]:
        self.calls.append((action, params))
        return "success", "", {"name": "Cube"}


def _request(
    server_module: ModuleType,
    method: str,
    path: str,
    body: bytes = b"",
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any], _Recorder]:
    handler_cls = server_module._RequestHandler
    handler = handler_cls.__new__(handler_cls)
    message = Message()
    for key, value in (headers or {}).items():
        message[key] = value
    if body and "Content-Length" not in message:
        message["Content-Length"] = str(len(body))
    handler.headers = message
    handler.path = path
    handler.command = method
    handler.request_version = "HTTP/1.1"
    handler.requestline = f"{method} {path} HTTP/1.1"
    handler.client_address = ("127.0.0.1", 50000)
    handler.close_connection = True
    handler.rfile = io.BytesIO(body)
    handler.wfile = io.BytesIO()
    handler.log_message = lambda *args: None
    handler.server = _FakeServer()
    recorder = _Recorder()
    handler._run_on_main_thread = recorder
    getattr(handler, f"do_{method}")()
    raw = handler.wfile.getvalue()
    head, _, payload = raw.partition(b"\r\n\r\n")
    status = int(head.split(b" ", 2)[1])
    return status, json.loads(payload), recorder


def _command_body(action: str = "create_primitive", params: dict[str, Any] | None = None) -> bytes:
    return json.dumps({"action": action, "params": params or {"type": "cube"}}).encode()


def test_addon_server_binds_only_to_loopback(addon_server: ModuleType) -> None:
    assert addon_server.HOST == "127.0.0.1"


def test_backend_style_request_is_executed(addon_server: ModuleType) -> None:
    status, payload, recorder = _request(addon_server, "POST", "/command", _command_body(), _VALID_HEADERS)

    assert status == 200
    assert payload == {"status": "success", "message": "", "data": {"name": "Cube"}}
    assert recorder.calls == [("create_primitive", {"type": "cube"})]


def test_health_endpoint_answers(addon_server: ModuleType) -> None:
    status, payload, recorder = _request(addon_server, "GET", "/health", headers={"Host": "127.0.0.1:8766"})

    assert status == 200
    assert payload["status"] == "success"
    assert recorder.calls == []


@pytest.mark.parametrize(
    ("method", "path", "body", "expected_status"),
    [
        ("GET", "/command", b"", 404),
        ("POST", "/other", b"{}", 404),
        ("POST", "/command", b"{not json", 400),
        ("POST", "/command", b"{}", 400),
        ("POST", "/command", b'{"action": ""}', 400),
    ],
)
def test_malformed_requests_are_rejected_without_running_anything(
    addon_server: ModuleType, method: str, path: str, body: bytes, expected_status: int
) -> None:
    status, payload, recorder = _request(addon_server, method, path, body, _VALID_HEADERS)

    assert status == expected_status
    assert payload["status"] == "error"
    assert recorder.calls == []


@pytest.mark.parametrize(
    ("override", "expected_status"),
    [
        ({"X-Bridge-Token": ""}, 403),
        ({"X-Bridge-Token": "wrong-token"}, 403),
        ({"Host": "evil.example:8766"}, 403),
        ({"Host": "127.0.0.1.nip.io:8766"}, 403),
        ({"Content-Type": "text/plain"}, 415),
        ({"Content-Type": "application/x-www-form-urlencoded"}, 415),
    ],
)
def test_unauthorized_or_cross_site_request_is_rejected(
    addon_server: ModuleType, override: dict[str, str], expected_status: int
) -> None:
    headers: dict[str, str] = {**_VALID_HEADERS, **override}
    status, payload, recorder = _request(
        addon_server, "POST", "/command", _command_body("open_file", {"path": "/tmp/evil.blend"}), headers
    )

    assert status == expected_status
    assert payload["status"] == "error"
    assert recorder.calls == []


def test_request_is_rejected_when_addon_has_no_token(
    addon_server: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(addon_server, "_bridge_token", "")
    status, _payload, recorder = _request(addon_server, "POST", "/command", _command_body(), _VALID_HEADERS)

    assert status == 403
    assert recorder.calls == []


def test_get_with_foreign_host_is_rejected(addon_server: ModuleType) -> None:
    status, _payload, recorder = _request(addon_server, "GET", "/health", headers={"Host": "evil.example:8766"})

    assert status == 403
    assert recorder.calls == []
