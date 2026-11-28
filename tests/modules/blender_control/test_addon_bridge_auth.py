from __future__ import annotations

import importlib.util
from email.message import Message
from pathlib import Path
from types import ModuleType

import pytest

_ADDON_AUTH_PATH: Path = Path(__file__).resolve().parents[3] / "blender_addon" / "bridge_auth.py"
_PORT: int = 8766
_TOKEN: str = "secret-token"


def _load_addon_auth() -> ModuleType:
    spec = importlib.util.spec_from_file_location("blender_addon_bridge_auth_under_test", _ADDON_AUTH_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


addon_auth: ModuleType = _load_addon_auth()


def _headers(host: str | None, token: str | None, content_type: str | None) -> Message:
    message = Message()
    if host is not None:
        message["Host"] = host
    if token is not None:
        message["X-Bridge-Token"] = token
    if content_type is not None:
        message["Content-Type"] = content_type
    return message


def _status(headers: Message, expected_token: str = _TOKEN) -> int | None:
    rejection = addon_auth.check_post_request(headers, expected_token=expected_token, bind_host="127.0.0.1", port=_PORT)
    return None if rejection is None else rejection.status_code


def test_valid_post_is_accepted() -> None:
    assert _status(_headers(f"127.0.0.1:{_PORT}", _TOKEN, "application/json")) is None


@pytest.mark.parametrize(
    ("host", "token", "content_type", "expected"),
    [
        (f"127.0.0.1:{_PORT}", None, "application/json", 403),
        (f"127.0.0.1:{_PORT}", "wrong", "application/json", 403),
        ("rebind.attacker.test:8766", _TOKEN, "application/json", 403),
        (None, _TOKEN, "application/json", 403),
        (f"localhost:{_PORT}", _TOKEN, "text/plain", 415),
        (f"localhost:{_PORT}", _TOKEN, None, 415),
    ],
)
def test_rejections(host: str | None, token: str | None, content_type: str | None, expected: int) -> None:
    assert _status(_headers(host, token, content_type)) == expected


def test_placeholder_token_rejects_everything() -> None:
    assert _status(_headers(f"127.0.0.1:{_PORT}", "", "application/json"), expected_token="") == 403


def test_resolve_token_prefers_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(addon_auth.TOKEN_ENV_VAR, "env-token")

    assert addon_auth.resolve_token("embedded-token") == "env-token"


def test_resolve_token_uses_embedded_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(addon_auth.TOKEN_ENV_VAR, raising=False)

    assert addon_auth.resolve_token("embedded-token") == "embedded-token"


def test_resolve_token_treats_placeholder_as_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(addon_auth.TOKEN_ENV_VAR, raising=False)

    assert addon_auth.resolve_token(addon_auth.TOKEN_PLACEHOLDER) == ""
    assert addon_auth.resolve_token() == ""
