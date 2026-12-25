from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from core.log_format import JsonFormatter
from core.log_redaction import hide_quoted, scrub_secrets
from core.request_context import request_scope


def _format(message: str, *args: object, exc_info: Any = None) -> dict[str, Any]:
    record = logging.LogRecord("core.x", logging.INFO, "x.py", 1, message, args, exc_info)
    entry: dict[str, Any] = json.loads(JsonFormatter().format(record))
    return entry


def test_line_is_json_with_request_id_and_traceback() -> None:
    with request_scope("voice") as request_id:
        try:
            raise ValueError("boom")
        except ValueError as error:
            entry = _format("Failed\nbadly", exc_info=(type(error), error, error.__traceback__))
    assert entry["level"] == "INFO" and entry["logger"] == "core.x"
    assert entry["message"] == "Failed\nbadly"
    assert entry["request_id"] == request_id
    assert entry["exc"].endswith("ValueError: boom")
    assert "request_id" not in _format("later")


@pytest.mark.parametrize(
    ("message", "args", "safe"),
    [
        (
            "STT transcribed: %r (detected_language=%s, probability=%.2f)",
            ("напиши Ивану привет", "ru", 0.987),
            "STT transcribed: <скрыто, 19 симв.> (detected_language=ru, probability=0.99)",
        ),
        (
            "Command '%s' executed with params=%s",
            ("send", {"to": "Bob", "n": 2, "parts": ["hi"]}),
            "Command 'send' executed with params={'to': <скрыто, 3 симв.>, 'n': 2, 'parts': [<скрыто, 2 симв.>]}",
        ),
        ("Saved %s", (Path("/home/ann/Мои дела.docx"),), None),
        ("Adapter failed: %s", (RuntimeError("didn't match 'секретный план' at all"),), None),
        ("Бот сказал «купи хлеб»", (), "Бот сказал <скрыто, 9 симв.>"),
    ],
)
def test_safe_message_hides_what_the_user_said(message: str, args: tuple[object, ...], safe: str | None) -> None:
    entry = _format(message, *args)
    if safe is not None:
        assert entry["safe"] == safe
    else:
        assert "секретный" not in entry.get("safe", entry["message"])


def test_safe_is_omitted_when_there_is_nothing_to_hide() -> None:
    assert "safe" not in _format("Loaded %d entries for %s", 5, "core.voice")


@pytest.mark.parametrize(
    "secret",
    [
        "sk-ant-" + "a1B2" * 6,
        "AIza" + "SyA" + "1234567890abcdefghijklmnopqrstuv",
        "ghp_abcdefghijklmnopqrstuvwxyz0123456789",
        "123456789:AAEhBP0av28abcdefghijklmnopqrstuvwxy",
        "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcDEF123",
    ],
)
def test_keys_never_reach_the_log_file(secret: str) -> None:
    for message in (f"key {secret} rejected", f"GET https://api.example.com/{secret}/send", f"?key={secret}&x=1"):
        assert secret not in json.dumps(_format(message))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("https://x.test/?token=abc123&lang=ru", "https://x.test/?token=***&lang=ru"),
        ("{'api_key': 'abc123', 'n': 1}", "{'api_key': '***', 'n': 1}"),
        ("http://user:pa55@host/", "http://user:***@host/"),
        ("Authorization: Bearer abcdefgh12345", "Authorization: Bearer ***"),
        ("/bot123456789:AAEhBP0av28abcdefghijklmnopqrstuvwxy/send", "/bot***/send"),
        ("max_tokens reached, token refreshed", "max_tokens reached, token refreshed"),
        ("api_key=None", "api_key=None"),
    ],
)
def test_scrub_secrets(text: str, expected: str) -> None:
    assert scrub_secrets(text) == expected


def test_quotes_inside_words_do_not_shift_the_pairs() -> None:
    assert hide_quoted("can't open 'мой файл', won't retry") == "can't open <скрыто, 8 симв.>, won't retry"
    assert hide_quoted("No module named 'torch'") == "No module named 'torch'"
