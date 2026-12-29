from __future__ import annotations

import io

import docx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.teleprompter import importer
from modules.teleprompter.domain import TeleprompterError
from modules.teleprompter.http_api import router


def test_docx_unpacked_size_is_limited(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(importer, "MAX_XML_BYTES", 200_000)
    document = docx.Document()
    document.add_paragraph("A" * 400_000)
    buffer = io.BytesIO()
    document.save(buffer)
    with pytest.raises(TeleprompterError):
        importer.import_document("a.docx", buffer.getvalue())


def test_huge_script_id_is_a_client_error() -> None:
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app, raise_server_exceptions=False)
    assert client.get(f"/api/teleprompter/scripts/{2**70}").status_code in (404, 422)
