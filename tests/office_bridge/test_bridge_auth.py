from __future__ import annotations

from email.message import Message

import bridge_auth
import pytest

_PORT: int = 8767
_TOKEN: str = "secret-token"


def _headers(**values: str) -> Message:
    message = Message()
    for name, value in values.items():
        message[name.replace("_", "-")] = value
    return message


def _valid_post_headers() -> Message:
    return _headers(Host=f"127.0.0.1:{_PORT}", X_Bridge_Token=_TOKEN, Content_Type="application/json")


def _check_post(headers: Message, *, expected_token: str = _TOKEN) -> bridge_auth.BridgeRejection | None:
    return bridge_auth.check_post_request(headers, expected_token=expected_token, bind_host="127.0.0.1", port=_PORT)


def test_valid_post_is_accepted() -> None:
    assert _check_post(_valid_post_headers()) is None


def test_localhost_host_and_json_charset_are_accepted() -> None:
    headers = _headers(Host=f"localhost:{_PORT}", X_Bridge_Token=_TOKEN, Content_Type="application/json; charset=utf-8")

    assert _check_post(headers) is None


def test_header_names_are_case_insensitive() -> None:
    headers = _headers(host=f"127.0.0.1:{_PORT}", x_bridge_token=_TOKEN, content_type="application/json")

    assert _check_post(headers) is None


@pytest.mark.parametrize("token", [None, "", "wrong", _TOKEN + "x"])
def test_missing_or_wrong_token_is_forbidden(token: str | None) -> None:
    headers = _headers(Host=f"127.0.0.1:{_PORT}", Content_Type="application/json")
    if token is not None:
        headers["X-Bridge-Token"] = token

    rejection = _check_post(headers)

    assert rejection is not None
    assert rejection.status_code == 403


def test_empty_expected_token_rejects_everything() -> None:
    headers = _headers(Host=f"127.0.0.1:{_PORT}", X_Bridge_Token="", Content_Type="application/json")

    rejection = _check_post(headers, expected_token="")

    assert rejection is not None
    assert rejection.status_code == 403


@pytest.mark.parametrize(
    "host",
    [
        None,
        "",
        "evil.example.com",
        f"evil.example.com:{_PORT}",
        "127.0.0.1",
        "127.0.0.1:9999",
        f"127.0.0.1.nip.io:{_PORT}",
    ],
)
def test_foreign_host_is_forbidden(host: str | None) -> None:
    headers = _headers(X_Bridge_Token=_TOKEN, Content_Type="application/json")
    if host is not None:
        headers["Host"] = host

    rejection = _check_post(headers)

    assert rejection is not None
    assert rejection.status_code == 403


@pytest.mark.parametrize(
    "content_type", [None, "text/plain", "application/x-www-form-urlencoded", "multipart/form-data"]
)
def test_non_json_content_type_is_unsupported(content_type: str | None) -> None:
    headers = _headers(Host=f"127.0.0.1:{_PORT}", X_Bridge_Token=_TOKEN)
    if content_type is not None:
        headers["Content-Type"] = content_type

    rejection = _check_post(headers)

    assert rejection is not None
    assert rejection.status_code == 415


def test_get_checks_host_only() -> None:
    assert bridge_auth.check_get_request(_headers(Host=f"127.0.0.1:{_PORT}"), bind_host="127.0.0.1", port=_PORT) is None
    rejection = bridge_auth.check_get_request(_headers(Host="attacker.test"), bind_host="127.0.0.1", port=_PORT)
    assert rejection is not None
    assert rejection.status_code == 403


def test_custom_bind_host_is_allowed_but_wildcard_is_not() -> None:
    assert f"192.168.1.5:{_PORT}" in bridge_auth.allowed_hosts("192.168.1.5", _PORT)
    assert f"0.0.0.0:{_PORT}" not in bridge_auth.allowed_hosts("0.0.0.0", _PORT)


def test_token_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(bridge_auth.TOKEN_ENV_VAR, "  env-token \n")
    assert bridge_auth.token_from_env() == "env-token"
    monkeypatch.delenv(bridge_auth.TOKEN_ENV_VAR)
    assert bridge_auth.token_from_env() == ""
