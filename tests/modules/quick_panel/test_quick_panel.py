from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.quick_panel.http_api import MAX_PINS, router

PINS = "/api/quick-panel/pins"


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def _pin(pin_id: str, title: str = "Название", icon: str | None = None) -> dict[str, str | None]:
    return {"id": pin_id, "title": title, "icon": icon}


def test_pins_keep_their_order(client: TestClient) -> None:
    assert client.get(PINS).json() == []
    pins = [
        _pin("game:chess"),
        _pin("command:mute", icon="VolumeX"),
        _pin("set:7"),
        _pin("settings:voice"),
        _pin("custom:ab12"),
        _pin("training:general"),
    ]
    assert client.put(PINS, json=pins).json() == pins
    assert client.get(PINS).json() == pins
    client.put(PINS, json=pins[::-1])
    assert client.get(PINS).json() == pins[::-1]
    client.put(PINS, json=[])
    assert client.get(PINS).json() == []


def test_repeated_pin_is_stored_once(client: TestClient) -> None:
    saved = client.put(PINS, json=[_pin("page:learning", "Первый"), _pin("set:1"), _pin("page:learning", "Второй")])
    assert [(pin["id"], pin["title"]) for pin in saved.json()] == [("page:learning", "Первый"), ("set:1", "Название")]


@pytest.mark.parametrize(
    "pins",
    [
        [_pin("chess")],
        [_pin("other:chess")],
        [_pin("game:../x")],
        [_pin("game:chess", "")],
        [_pin(f"set:{number}") for number in range(MAX_PINS + 1)],
    ],
)
def test_wrong_pins_are_rejected_and_nothing_is_lost(client: TestClient, pins: list[dict[str, str | None]]) -> None:
    client.put(PINS, json=[_pin("game:chess")])
    assert client.put(PINS, json=pins).status_code == 422
    assert len(client.get(PINS).json()) == 1
