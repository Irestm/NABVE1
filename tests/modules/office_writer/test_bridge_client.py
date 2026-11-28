from __future__ import annotations

from dataclasses import replace
from typing import Any

import httpx
import pytest

from core import bridge_auth as bridge_auth_module

from modules.office_writer import bridge_client as bridge_client_module
from modules.office_writer.bridge_client import (
    DEFAULT_COMMAND_TIMEOUT_SECONDS,
    OfficeWriterBridgeClient,
    OfficeWriterUnavailableError,
    OPEN_DOCUMENT_TIMEOUT_SECONDS,
)


class _FakeResponse:
    def __init__(self, *, status_code: int = 200, json_body: Any = None, json_error: bool = False) -> None:
        self.status_code = status_code
        self._json_body = json_body
        self._json_error = json_error

    def json(self) -> Any:
        if self._json_error:
            raise ValueError("not json")
        return self._json_body


class _FakeAsyncClient:
    last_timeout: float | None = None
    get_response: _FakeResponse | Exception | None = None
    post_response: _FakeResponse | Exception | None = None
    last_post_url: str | None = None
    last_post_json: Any = None
    last_post_headers: dict[str, str] | None = None

    def __init__(self, *, timeout: float) -> None:
        type(self).last_timeout = timeout

    async def __aenter__(self) -> "_FakeAsyncClient":
        return self

    async def __aexit__(self, *_args: object) -> None:
        return None

    async def get(self, url: str) -> _FakeResponse:
        if isinstance(type(self).get_response, Exception):
            raise type(self).get_response
        assert type(self).get_response is not None
        return type(self).get_response

    async def post(self, url: str, *, json: Any, headers: dict[str, str] | None = None) -> _FakeResponse:
        type(self).last_post_url = url
        type(self).last_post_json = json
        type(self).last_post_headers = headers
        if isinstance(type(self).post_response, Exception):
            raise type(self).post_response
        assert type(self).post_response is not None
        return type(self).post_response


class _FakeScriptPath:
    """Path.exists() is unpatchable per-instance (pathlib slots out
    arbitrary attributes), so ensure_bridge_running tests swap out the whole
    _BRIDGE_SCRIPT module attribute for one of these instead."""

    def __init__(self, *, exists: bool) -> None:
        self._exists = exists

    def exists(self) -> bool:
        return self._exists

    def __str__(self) -> str:
        return "/fake/office_bridge/writer_server.py"


@pytest.fixture(autouse=True)
def _patch_async_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bridge_client_module.httpx, "AsyncClient", _FakeAsyncClient)


@pytest.mark.asyncio
async def test_is_bridge_running_true_on_200() -> None:
    _FakeAsyncClient.get_response = _FakeResponse(status_code=200)
    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)

    assert await client.is_bridge_running() is True


@pytest.mark.asyncio
async def test_is_bridge_running_false_on_non_200() -> None:
    _FakeAsyncClient.get_response = _FakeResponse(status_code=500)
    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)

    assert await client.is_bridge_running() is False


@pytest.mark.asyncio
async def test_is_bridge_running_false_on_http_error() -> None:
    _FakeAsyncClient.get_response = httpx.ConnectError("refused")
    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)

    assert await client.is_bridge_running() is False


@pytest.mark.asyncio
async def test_ensure_bridge_running_skips_spawn_when_already_up(monkeypatch: pytest.MonkeyPatch) -> None:
    _FakeAsyncClient.get_response = _FakeResponse(status_code=200)
    spawned = False

    def fake_popen(*args: Any, **kwargs: Any) -> None:
        nonlocal spawned
        spawned = True

    monkeypatch.setattr(bridge_client_module.subprocess, "Popen", fake_popen)
    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)

    await client.ensure_bridge_running()

    assert spawned is False


@pytest.mark.asyncio
async def test_ensure_bridge_running_spawns_and_waits_for_health(monkeypatch: pytest.MonkeyPatch) -> None:
    responses = iter(
        [
            httpx.ConnectError("refused"),  # initial check: not up yet
            httpx.ConnectError("refused"),  # first poll after spawning
            _FakeResponse(status_code=200),  # second poll: up
        ]
    )

    class _SequencedClient(_FakeAsyncClient):
        async def get(self, url: str) -> _FakeResponse:
            next_response = next(responses)
            if isinstance(next_response, Exception):
                raise next_response
            return next_response

    monkeypatch.setattr(bridge_client_module.httpx, "AsyncClient", _SequencedClient)
    monkeypatch.setattr(bridge_client_module.asyncio, "sleep", _no_sleep)

    spawn_args: list[Any] = []

    def fake_popen(args: list[str], **kwargs: Any) -> None:
        spawn_args.append(args)

    monkeypatch.setattr(bridge_client_module.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(bridge_client_module, "_BRIDGE_SCRIPT", _FakeScriptPath(exists=True))

    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)
    await client.ensure_bridge_running()

    assert len(spawn_args) == 1
    assert "--host" in spawn_args[0]
    assert "--port" in spawn_args[0]


@pytest.mark.asyncio
async def test_ensure_bridge_running_raises_when_script_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    _FakeAsyncClient.get_response = httpx.ConnectError("refused")
    monkeypatch.setattr(bridge_client_module, "_BRIDGE_SCRIPT", _FakeScriptPath(exists=False))
    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)

    with pytest.raises(OfficeWriterUnavailableError):
        await client.ensure_bridge_running()


@pytest.mark.asyncio
async def test_ensure_bridge_running_raises_when_never_comes_up(monkeypatch: pytest.MonkeyPatch) -> None:
    _FakeAsyncClient.get_response = httpx.ConnectError("refused")
    monkeypatch.setattr(bridge_client_module.subprocess, "Popen", lambda *a, **k: None)
    monkeypatch.setattr(bridge_client_module, "_BRIDGE_SCRIPT", _FakeScriptPath(exists=True))
    monkeypatch.setattr(bridge_client_module.asyncio, "sleep", _no_sleep)
    # A negative timeout puts the deadline in the past relative to
    # time.monotonic() right away, so the poll loop exits on its first
    # check instead of actually waiting BRIDGE_STARTUP_TIMEOUT_SECONDS.
    monkeypatch.setattr(bridge_client_module, "BRIDGE_STARTUP_TIMEOUT_SECONDS", -1.0)

    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)

    with pytest.raises(OfficeWriterUnavailableError):
        await client.ensure_bridge_running()


async def _no_sleep(_seconds: float) -> None:
    return None


@pytest.mark.asyncio
async def test_ensure_bridge_running_spawns_server_win_with_this_interpreter_on_windows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # _IS_WINDOWS/_BRIDGE_SCRIPT are computed once at import time from the
    # real platform.system() (False/server.py here, since tests run on
    # Linux) — monkeypatching platform.system() at test time wouldn't
    # retroactively change them, so this simulates "if this had been
    # computed on Windows" by patching both directly, same as
    # _FakeScriptPath already does for the "script missing" case above.
    import sys

    responses = iter(
        [
            httpx.ConnectError("refused"),  # initial check: not up yet
            _FakeResponse(status_code=200),  # first poll after spawning: up
        ]
    )

    class _SequencedClient(_FakeAsyncClient):
        async def get(self, url: str) -> _FakeResponse:
            next_response = next(responses)
            if isinstance(next_response, Exception):
                raise next_response
            return next_response

    monkeypatch.setattr(bridge_client_module.httpx, "AsyncClient", _SequencedClient)
    monkeypatch.setattr(bridge_client_module.asyncio, "sleep", _no_sleep)
    monkeypatch.setattr(bridge_client_module, "_IS_WINDOWS", True)
    monkeypatch.setattr(bridge_client_module, "_BRIDGE_SCRIPT", _FakeScriptPath(exists=True))
    spawn_args: list[Any] = []

    def fake_popen(args: Any, **kwargs: Any) -> None:
        spawn_args.append(args)

    monkeypatch.setattr(bridge_client_module.subprocess, "Popen", fake_popen)
    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)

    await client.ensure_bridge_running()

    assert spawn_args[0][0] == sys.executable


@pytest.mark.asyncio
async def test_send_command_returns_payload_on_success() -> None:
    _FakeAsyncClient.post_response = _FakeResponse(json_body={"status": "success", "message": "", "data": {}})
    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)

    result = await client.send_command("insert_text", {"content": "hi"})

    assert result == {"status": "success", "message": "", "data": {}}
    assert _FakeAsyncClient.last_post_url == "http://127.0.0.1:8767/command"
    assert _FakeAsyncClient.last_post_json == {"action": "insert_text", "params": {"content": "hi"}}


@pytest.mark.asyncio
async def test_send_command_uses_default_timeout_for_ordinary_actions() -> None:
    _FakeAsyncClient.post_response = _FakeResponse(json_body={"status": "success"})
    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)

    await client.send_command("insert_text", {})

    assert _FakeAsyncClient.last_timeout == DEFAULT_COMMAND_TIMEOUT_SECONDS


@pytest.mark.asyncio
async def test_send_command_uses_longer_timeout_for_open_document() -> None:
    _FakeAsyncClient.post_response = _FakeResponse(json_body={"status": "success"})
    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)

    await client.send_command("open_document", {})

    assert _FakeAsyncClient.last_timeout == OPEN_DOCUMENT_TIMEOUT_SECONDS


@pytest.mark.asyncio
async def test_send_command_raises_on_timeout() -> None:
    _FakeAsyncClient.post_response = httpx.TimeoutException("timed out")
    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)

    with pytest.raises(OfficeWriterUnavailableError):
        await client.send_command("insert_text", {})


@pytest.mark.asyncio
async def test_send_command_raises_on_http_error() -> None:
    _FakeAsyncClient.post_response = httpx.ConnectError("refused")
    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)

    with pytest.raises(OfficeWriterUnavailableError):
        await client.send_command("insert_text", {})


@pytest.mark.asyncio
async def test_send_command_raises_on_non_json_response() -> None:
    _FakeAsyncClient.post_response = _FakeResponse(json_error=True)
    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)

    with pytest.raises(OfficeWriterUnavailableError):
        await client.send_command("insert_text", {})


@pytest.mark.asyncio
async def test_send_command_raises_when_status_key_missing() -> None:
    _FakeAsyncClient.post_response = _FakeResponse(json_body={"message": "no status field"})
    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)

    with pytest.raises(OfficeWriterUnavailableError):
        await client.send_command("insert_text", {})


@pytest.mark.asyncio
async def test_send_command_sends_bridge_token_header(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bridge_auth_module, "settings", replace(bridge_auth_module.settings, bridge_token="secret-123"))
    _FakeAsyncClient.post_response = _FakeResponse(json_body={"status": "success"})
    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)

    await client.send_command("noop")

    assert _FakeAsyncClient.last_post_headers == {"X-Bridge-Token": "secret-123"}


@pytest.mark.asyncio
async def test_ensure_bridge_running_passes_token_via_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bridge_auth_module, "settings", replace(bridge_auth_module.settings, bridge_token="secret-123"))
    responses = iter([httpx.ConnectError("refused"), _FakeResponse(status_code=200)])

    class _SequencedClient(_FakeAsyncClient):
        async def get(self, url: str) -> _FakeResponse:
            response = next(responses)
            if isinstance(response, Exception):
                raise response
            return response

    spawn_kwargs: list[dict[str, Any]] = []

    def fake_popen(*args: Any, **kwargs: Any) -> None:
        spawn_kwargs.append(kwargs)

    monkeypatch.setattr(bridge_client_module.httpx, "AsyncClient", _SequencedClient)
    monkeypatch.setattr(bridge_client_module.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(bridge_client_module, "_BRIDGE_SCRIPT", _FakeScriptPath(exists=True))
    monkeypatch.setattr(bridge_client_module, "BRIDGE_STARTUP_POLL_SECONDS", 0.0)
    client = OfficeWriterBridgeClient(host="127.0.0.1", port=8767)

    await client.ensure_bridge_running()

    assert spawn_kwargs[0]["env"]["NABVE_BRIDGE_TOKEN"] == "secret-123"
