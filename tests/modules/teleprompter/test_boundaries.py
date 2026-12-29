from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.teleprompter import importer
from modules.teleprompter.domain import TeleprompterError
from modules.teleprompter.http_api import MAX_CONTENT_CHARS, router
from modules.teleprompter.importer import import_document
from modules.teleprompter.settings import DEFAULT_SETTINGS
from modules.teleprompter.uow import TeleprompterUnitOfWork

ROOT = "/api/teleprompter"
NAMESPACES = (
    'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
    'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"'
)


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def _odt(body: str, encoding: str = "utf-8", bom: bytes = b"") -> bytes:
    xml = (
        f'<?xml version="1.0" encoding="{encoding}"?><office:document-content {NAMESPACES}>'
        f"<office:body>{body}</office:body></office:document-content>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("content.xml", bom + xml.encode(encoding))
    return buffer.getvalue()


def _text(body: str) -> str:
    return f"<office:text>{body}</office:text>"


@pytest.mark.parametrize(
    "encoding, bom",
    [("utf-8", b""), ("utf-8", b"\xef\xbb\xbf"), ("utf-16", b""), ("windows-1251", b""), ("koi8-u", b"")],
)
def test_odt_encodings(encoding: str, bom: bytes) -> None:
    imported = import_document("Промова.odt", _odt(_text("<text:p>Привіт, їжак</text:p>"), encoding, bom))
    assert (imported.title, imported.content) == ("Промова", "<p>Привіт, їжак</p>")


def test_odt_markup_is_escaped_and_notes_are_skipped() -> None:
    body = (
        "<text:p>&lt;script&gt; 😀<text:s text:c='3'/><text:tab/>"
        "конец<text:note><text:p>сноска</text:p></text:note>.</text:p><text:tracked-changes/>"
    )
    assert import_document("a.odt", _odt(_text(body))).content == "<p>&lt;script&gt; 😀    конец.</p>"


def test_odt_without_text_is_empty() -> None:
    assert import_document("a.odt", _odt("")).content == ""


def test_file_size_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    data = _odt(_text("<text:p>x</text:p>"))
    monkeypatch.setattr(importer, "MAX_FILE_BYTES", len(data))
    assert import_document("a.odt", data).content == "<p>x</p>"
    monkeypatch.setattr(importer, "MAX_FILE_BYTES", len(data) - 1)
    with pytest.raises(TeleprompterError, match="слишком большой"):
        import_document("a.odt", data)
    monkeypatch.undo()
    monkeypatch.setattr(importer, "MAX_XML_BYTES", 10)
    with pytest.raises(TeleprompterError, match="слишком большой"):
        import_document("a.odt", data)


@pytest.mark.parametrize(
    "title, content, status",
    [("я" * 200, "x", 200), ("я" * 201, "x", 422), ("a", "x" * MAX_CONTENT_CHARS, 200)]
    + [("a", "x" * (MAX_CONTENT_CHARS + 1), 422)],
)
def test_script_length_limits(client: TestClient, title: str, content: str, status: int) -> None:
    assert client.post(f"{ROOT}/scripts", json={"title": title, "content": content}).status_code == status


@pytest.mark.parametrize(
    "field, value, status",
    [("font_size", 2, 200), ("font_size", 20, 200), ("font_size", 20.01, 422), ("velocity", 0, 200)]
    + [("velocity", 21, 422), ("reading_line", 95, 200), ("reading_line", 96, 422), ("countdown_seconds", 0, 422)],
)
def test_settings_edges(client: TestClient, field: str, value: float, status: int) -> None:
    body = {**DEFAULT_SETTINGS.model_dump(), field: value}
    assert client.put(f"{ROOT}/settings", json=body).status_code == status


def test_reopening_an_initially_empty_file_keeps_the_data(tmp_path: Path) -> None:
    path = tmp_path / "empty.db"
    path.touch()
    with TeleprompterUnitOfWork(path) as uow:
        uow.settings.save("{}")
        uow.commit()
    for _ in range(2):
        with TeleprompterUnitOfWork(path) as uow:
            assert uow.settings.load() == "{}"
