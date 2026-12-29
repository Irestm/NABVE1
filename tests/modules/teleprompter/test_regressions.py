from __future__ import annotations

import io
import zipfile

from fastapi.testclient import TestClient

from core.config import settings
from core.main import app
from modules.teleprompter.importer import import_document

ROOT = "/api/teleprompter"
client = TestClient(
    app,
    headers={"X-Assistant-Token": settings.api_token, "Content-Type": "application/json"},
    raise_server_exceptions=False,
)
DRAWING = """<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
 xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"><office:body><office:text>
<text:p>До<draw:frame>{frame}</draw:frame> после</text:p></office:text></office:body></office:document-content>"""


def _odt(frame: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("content.xml", DRAWING.format(frame=frame))
    return buffer.getvalue()


def test_picture_description_does_not_get_into_the_speech() -> None:
    frame = "<draw:image/><svg:title>Логотип</svg:title><svg:desc>Синий круг</svg:desc>"
    assert import_document("a.odt", _odt(frame)).content == "<p>До после</p>"


def test_paragraphs_of_a_text_box_are_not_glued_together() -> None:
    frame = "<draw:text-box><text:p>раз</text:p><text:p>два</text:p></draw:text-box>"
    assert "раздва" not in import_document("a.odt", _odt(frame)).content


def test_half_of_an_emoji_does_not_break_saving() -> None:
    body = b'{"title": "a", "content": "<p>\\ud83d</p>"}'
    assert client.post(f"{ROOT}/scripts", content=body).status_code < 500


def test_a_huge_script_id_is_not_a_server_error() -> None:
    assert client.get(f"{ROOT}/scripts/{2**63}").status_code in (404, 422)
