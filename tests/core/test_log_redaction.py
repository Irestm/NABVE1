from __future__ import annotations

import time
from typing import Any

import pytest

from core.log_redaction import REDACTED, hide_quoted, is_secret_key, redact, scrub_secrets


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


def test_secret_inside_a_non_secret_value_is_still_hidden() -> None:
    assert scrub_secrets("url=http://host/cb?access_token=abc123xyz") == "url=http://host/cb?access_token=***"


def test_jwt_after_a_key_is_hidden() -> None:
    jwt = "eyJhbGciOiJI.eyJzdWIiOiIx.c2lnbmF0dXJl"
    assert jwt not in scrub_secrets(f"Authorization: Bearer {jwt}")
    assert scrub_secrets(f"jwt {jwt}") == "jwt ***"


@pytest.mark.parametrize(
    "text",
    [
        "token" * 12000,
        "a" * 60000,
        "eyJ-" * 15000,
        "a-" * 30000,
        "«" * 60000,
        "“" * 60000,
    ],
)
def test_long_hostile_text_is_processed_in_linear_time(text: str) -> None:
    started = time.perf_counter()
    scrub_secrets(text)
    hide_quoted(text)
    assert time.perf_counter() - started < 1.0
