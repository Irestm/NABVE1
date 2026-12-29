from __future__ import annotations

import io
import json
import zipfile

import docx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.teleprompter.http_api import router
from modules.teleprompter.settings import DEFAULT_SETTINGS
from modules.teleprompter.uow import TeleprompterUnitOfWork

ROOT = "/api/teleprompter"
ODT_CONTENT = """<?xml version="1.0"?>
<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><office:body><office:text>
<text:h>Заголовок</text:h><text:p>a &lt; b<text:s text:c="2"/><text:span>жирный</text:span> хвост<text:line-break/>строка</text:p>
<text:list><text:list-item><text:p>пункт</text:p></text:list-item></text:list><text:p/>
</office:text></office:body></office:document-content>"""


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def _odt(content: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("content.xml", content)
    return buffer.getvalue()


def test_script_lifecycle(client: TestClient) -> None:
    created = client.post(f"{ROOT}/scripts", json={"title": "  Моя   речь ", "content": "<p>Привет</p>"}).json()
    assert created["title"] == "Моя речь"
    other = client.post(f"{ROOT}/scripts", json={"title": "Вторая", "content": ""}).json()
    path = f"{ROOT}/scripts/{created['id']}"
    assert client.put(path, json={"title": "Речь", "content": "<p>Пока</p>"}).status_code == 200
    assert client.get(path).json()["content"] == "<p>Пока</p>"
    assert [item["id"] for item in client.get(f"{ROOT}/scripts").json()] == [created["id"], other["id"]]
    assert client.delete(path).status_code == 200
    assert client.get(path).status_code == 404


def test_missing_script_and_empty_title(client: TestClient) -> None:
    body = {"title": "x", "content": ""}
    assert client.put(f"{ROOT}/scripts/99", json=body).status_code == 404
    assert client.delete(f"{ROOT}/scripts/99").status_code == 404
    assert client.post(f"{ROOT}/scripts", json={"title": "  ", "content": ""}).status_code == 400


def test_settings_round_trip(client: TestClient) -> None:
    settings = client.get(f"{ROOT}/settings").json()
    assert settings == DEFAULT_SETTINGS.model_dump()
    settings["font_size"] = 9.5
    settings["keys"]["toggle"] = "Ctrl+Space"
    assert client.put(f"{ROOT}/settings", json=settings).status_code == 200
    assert client.get(f"{ROOT}/settings").json() == settings


@pytest.mark.parametrize(("field", "value"), [("font_size", 90), ("text_color", "red"), ("at_end", "explode")])
def test_settings_reject_bad_values(client: TestClient, field: str, value: object) -> None:
    settings = {**DEFAULT_SETTINGS.model_dump(), field: value}
    assert client.put(f"{ROOT}/settings", json=settings).status_code == 422


@pytest.mark.parametrize("stored", ["not json", "[]", json.dumps({"font_size": "huge"}), json.dumps({"keys": None})])
def test_damaged_settings_fall_back_to_defaults(client: TestClient, stored: str) -> None:
    with TeleprompterUnitOfWork() as uow:
        uow.settings.save(stored)
        uow.commit()
    assert client.get(f"{ROOT}/settings").json() == DEFAULT_SETTINGS.model_dump()


def test_older_settings_get_new_fields(client: TestClient) -> None:
    with TeleprompterUnitOfWork() as uow:
        uow.settings.save(json.dumps({"font_size": 8, "keys": {"toggle": "KeyP"}}))
        uow.commit()
    settings = client.get(f"{ROOT}/settings").json()
    assert (settings["font_size"], settings["keys"]["toggle"]) == (8, "KeyP")
    assert settings["keys"]["faster"] == DEFAULT_SETTINGS.keys.faster


def test_import_docx(client: TestClient) -> None:
    document = docx.Document()
    document.add_heading("Тема", level=1)
    document.add_paragraph().add_run("важно").bold = True
    buffer = io.BytesIO()
    document.save(buffer)
    imported = client.post(f"{ROOT}/import", files={"file": ("Речь.docx", buffer.getvalue())}).json()
    assert imported["title"] == "Речь"
    assert "<h1>Тема</h1>" in imported["content"] and "<strong>важно</strong>" in imported["content"]


def test_import_odt(client: TestClient) -> None:
    imported = client.post(f"{ROOT}/import", files={"file": ("a.ODT", _odt(ODT_CONTENT))}).json()
    assert imported["content"] == ("<h2>Заголовок</h2><p>a &lt; b  жирный хвост<br>строка</p><p>пункт</p><p><br></p>")


@pytest.mark.parametrize("name", ["a.docx", "a.odt", "a.pdf", ""])
def test_import_rejects_bad_files(client: TestClient, name: str) -> None:
    response = client.post(f"{ROOT}/import", files={"file": (name or "noext", b"garbage")})
    assert response.status_code == 400
