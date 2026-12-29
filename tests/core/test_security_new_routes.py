from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from core.config import settings
from core.main import app

client: TestClient = TestClient(app)
PIN: dict[str, str] = {"id": "set:1", "title": "a"}
ROUTES: list[tuple[str, str]] = [
    ("GET", "/api/flashcards/sets"),
    ("POST", "/api/flashcards/import"),
    ("POST", "/api/flashcards/cards/1/speech"),
    ("GET", "/api/teleprompter/scripts"),
    ("POST", "/api/teleprompter/import"),
    ("PUT", "/api/teleprompter/settings"),
    ("PUT", "/api/quick-panel/pins"),
    ("POST", "/api/custom_commands/abc/run"),
]
FOREIGN_HEADERS: list[dict[str, str]] = [
    {"Origin": "https://evil.test"},
    {"Host": "evil.test"},
    {"Host": "192.168.1.5:8756", "Origin": "http://192.168.1.5:8756"},
    {"Origin": "null", "X-Forwarded-For": "127.0.0.1"},
]


@pytest.mark.parametrize("headers", FOREIGN_HEADERS)
@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_origin_and_host_do_not_replace_the_token(method: str, path: str, headers: dict[str, str]) -> None:
    assert client.request(method, path, headers=headers).status_code == 401


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_wordpress_token_does_not_open_new_routes(method: str, path: str) -> None:
    headers = {"X-Assistant-Token": settings.wordpress_token}
    assert client.request(method, path, headers=headers).status_code == 401


@pytest.mark.parametrize(
    "pins",
    [
        [{**PIN, "id": "set:1\n"}],
        [{**PIN, "id": "javascript:alert"}],
        [{**PIN, "id": "page:../../x"}],
        [{**PIN, "title": "x" * 201}],
        [{**PIN, "id": f"set:{index}"} for index in range(41)],
    ],
)
def test_pins_reject_hostile_input(pins: list[dict[str, Any]]) -> None:
    response = client.put("/api/quick-panel/pins", json=pins, headers={"X-Assistant-Token": settings.api_token})
    assert response.status_code == 422
