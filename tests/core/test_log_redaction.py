from __future__ import annotations

from typing import Any

import pytest

from core.log_redaction import REDACTED, is_secret_key, redact


@pytest.mark.parametrize(
    "key",
    [
        "password",
        "Password",
        "master_password",
        "passwd",
        "client_secret",
        "api_token",
        "API_KEY",
        "apikey",
        "credentials",
        "Authorization",
    ],
)
def test_secret_keys_are_recognized(key: str) -> None:
    assert is_secret_key(key)


@pytest.mark.parametrize("key", ["key", "service", "username", "text", "path", "keys", "name"])
def test_ordinary_keys_are_not_secret(key: str) -> None:
    assert not is_secret_key(key)


def test_redact_masks_nested_secrets_and_keeps_the_rest() -> None:
    params: dict[str, Any] = {
        "service": "mail",
        "password": "hunter2",
        "nested": {"api_key": "sk-1", "items": [{"token": "t"}, "plain"]},
        "pair": ({"secret": "s"}, 1),
    }

    assert redact(params) == {
        "service": "mail",
        "password": REDACTED,
        "nested": {"api_key": REDACTED, "items": [{"token": REDACTED}, "plain"]},
        "pair": ({"secret": REDACTED}, 1),
    }
    assert params["password"] == "hunter2"


def test_redact_passes_non_containers_through() -> None:
    assert redact("text") == "text"
    assert redact(None) is None
