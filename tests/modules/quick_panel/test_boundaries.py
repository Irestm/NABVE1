from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.quick_panel import service
from modules.quick_panel.domain import Pin
from modules.quick_panel.http_api import MAX_PINS, router
from modules.quick_panel.uow import QuickPanelUnitOfWork

PINS = "/api/quick-panel/pins"


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_a_full_panel_is_saved(client: TestClient) -> None:
    pins = [{"id": f"set:{number}", "title": "Набор", "icon": None} for number in range(MAX_PINS)]
    assert client.put(PINS, json=pins).status_code == 200
    assert client.get(PINS).json() == pins


@pytest.mark.parametrize(
    "pin_id, title, icon, status",
    [
        (f"set:{'a' * 80}", "😀" * 200, "i" * 60, 200),
        (f"set:{'a' * 81}", "x", None, 422),
        ("set:1", "x" * 201, None, 422),
        ("set:1", "x", "i" * 61, 422),
        ("set:1\n", "x", None, 422),
        ("set:", "x", None, 422),
    ],
)
def test_field_limits(client: TestClient, pin_id: str, title: str, icon: str | None, status: int) -> None:
    assert client.put(PINS, json=[{"id": pin_id, "title": title, "icon": icon}]).status_code == status


def test_simultaneous_saves_never_mix_two_lists() -> None:
    lists = [[Pin(f"set:{owner}-{index}", str(owner)) for index in range(5)] for owner in range(6)]
    service.save_pins([])
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(service.save_pins, lists * 3))
    assert service.list_pins() in lists


def test_reopening_an_initially_empty_file_keeps_the_pins(tmp_path: Path) -> None:
    path = tmp_path / "empty.db"
    path.touch()
    pin = Pin("page:learning", "Обучение")
    with QuickPanelUnitOfWork(path) as uow:
        uow.pins.replace_all([pin])
        uow.commit()
    for _ in range(2):
        with QuickPanelUnitOfWork(path) as uow:
            assert uow.pins.list_all() == [pin]
