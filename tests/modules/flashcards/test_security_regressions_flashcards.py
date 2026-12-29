from __future__ import annotations

import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.flashcards.http_api import router
from modules.flashcards.text import VOICE_LANGUAGES, parse_set_blocks

ROOT = "/api/flashcards"


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize("prefix", ["набор: a", "набор: a\nязык: a"])
def test_long_run_of_spaces_is_parsed_quickly(prefix: str) -> None:
    started = time.perf_counter()
    parse_set_blocks(prefix + " " * 25_000 + "b\nx - y")
    assert time.perf_counter() - started < 0.3


def test_import_does_not_store_an_unknown_language(client: TestClient) -> None:
    assert client.post(f"{ROOT}/import", json={"text": "набор: L\nязык: (zz)\na - b"}).status_code == 200
    assert client.get(f"{ROOT}/sets").json()["sets"][0]["lang"] in (None, *VOICE_LANGUAGES)


def test_huge_id_is_a_client_error(client: TestClient) -> None:
    assert client.get(f"{ROOT}/sets/{2**70}").status_code in (404, 422)
