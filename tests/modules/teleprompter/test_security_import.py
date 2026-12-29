from __future__ import annotations

import io
import zipfile
from pathlib import Path

import docx
import pytest

from modules.teleprompter import importer
from modules.teleprompter.domain import TeleprompterError

ODT_HEAD = (
    '<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
    'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><office:body><office:text>'
)
ODT_TAIL = "</office:text></office:body></office:document-content>"


def _odt(body: str, doctype: str = "") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("content.xml", doctype + ODT_HEAD + body + ODT_TAIL)
    return buffer.getvalue()


def _docx(marker: str, doctype: str, replacement: str) -> bytes:
    document = docx.Document()
    document.add_paragraph(marker)
    original = io.BytesIO()
    document.save(original)
    buffer = io.BytesIO()
    with zipfile.ZipFile(original) as source, zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as target:
        for name in source.namelist():
            data = source.read(name)
            if name == "word/document.xml":
                head, tail = data.decode("utf-8").split("?>", 1)
                data = f"{head}?>{doctype}{tail.replace(marker, replacement)}".encode()
            target.writestr(name, data)
    return buffer.getvalue()


def test_external_entities_do_not_read_local_files(tmp_path: Path) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("top-secret", encoding="utf-8")
    doctype = f'<!DOCTYPE x [<!ENTITY leak SYSTEM "{secret.as_uri()}">]>'
    with pytest.raises(TeleprompterError):
        importer.import_document("a.odt", _odt("<text:p>&leak;</text:p>", doctype))
    imported = importer.import_document("a.docx", _docx("MARKER", doctype, "Q&leak;Q"))
    assert "top-secret" not in imported.content


def test_entity_expansion_bomb_is_rejected() -> None:
    levels = "".join(f'<!ENTITY e{level} "{f"&e{level - 1};" * 10}">' for level in range(1, 9))
    doctype = f'<!DOCTYPE x [<!ENTITY e0 "{"A" * 1000}">{levels}]>'
    with pytest.raises(TeleprompterError):
        importer.import_document("a.odt", _odt("<text:p>&e8;</text:p>", doctype))
    with pytest.raises(TeleprompterError):
        importer.import_document("a.docx", _docx("MARKER", doctype, "&e8;"))


def test_odt_unpacked_size_is_limited(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(importer, "MAX_XML_BYTES", 10_000)
    with pytest.raises(TeleprompterError):
        importer.import_document("a.odt", _odt("A" * 20_000))


def test_deeply_nested_odt_is_a_clean_error() -> None:
    depth = 5_000
    with pytest.raises(TeleprompterError):
        importer.import_document("a.odt", _odt("<text:span>" * depth + "</text:span>" * depth))


def test_odt_markup_in_text_stays_text() -> None:
    body = "<text:p>&lt;script&gt;x&lt;/script&gt;<script>y</script></text:p>"
    assert importer.import_document("a.odt", _odt(body)).content == "<p>&lt;script&gt;x&lt;/script&gt;y</p>"


@pytest.mark.parametrize("name", ["../../etc/passwd.odt", "/etc/passwd.odt"])
def test_file_name_never_becomes_a_path(name: str) -> None:
    assert importer.import_document(name, _odt("<text:p>a</text:p>")).title == "passwd"
