from __future__ import annotations

import html
import io
import zipfile
from pathlib import PurePath
from xml.etree import ElementTree

from core.i18n import t
from core.logger import get_logger
from modules.teleprompter import messages
from modules.teleprompter.domain import ImportedText, TeleprompterError

logger = get_logger(__name__)

MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_XML_BYTES = 20 * 1024 * 1024
SVG_NS = "{urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0}"
TEXT_NS = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
OFFICE_NS = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
SKIPPED_TAGS: frozenset[str] = frozenset(
    {
        f"{TEXT_NS}note",
        f"{TEXT_NS}tracked-changes",
        f"{TEXT_NS}sequence-decls",
        f"{OFFICE_NS}annotation",
        f"{SVG_NS}title",
        f"{SVG_NS}desc",
    }
)


def _check_unpacked_size(archive: zipfile.ZipFile) -> None:
    if sum(item.file_size for item in archive.infolist() if item.filename.endswith((".xml", ".rels"))) > MAX_XML_BYTES:
        raise TeleprompterError(t(messages.FILE_TOO_LARGE))


def _docx_html(data: bytes) -> str:
    import mammoth

    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        _check_unpacked_size(archive)

    ignore_images = mammoth.images.img_element(lambda _image: {})
    return str(mammoth.convert_to_html(io.BytesIO(data), convert_image=ignore_images).value)


def _spaces(node: ElementTree.Element) -> str:
    count = node.get(f"{TEXT_NS}c", "1")
    return " " * min(int(count) if count.isdigit() else 1, 200)


def _inline_html(node: ElementTree.Element) -> str:
    parts: list[str] = [html.escape(node.text or "")]
    for child in node:
        if child.tag in (f"{TEXT_NS}s", f"{TEXT_NS}tab"):
            parts.append(_spaces(child))
        elif child.tag == f"{TEXT_NS}line-break":
            parts.append("<br>")
        elif child.tag not in SKIPPED_TAGS:
            if child.tag in (f"{TEXT_NS}p", f"{TEXT_NS}h"):
                parts.append("<br>")
            parts.append(_inline_html(child))
        parts.append(html.escape(child.tail or ""))
    return "".join(parts)


def _block_html(node: ElementTree.Element) -> list[str]:
    blocks: list[str] = []
    for child in node:
        if child.tag == f"{TEXT_NS}h":
            blocks.append(f"<h2>{_inline_html(child)}</h2>")
        elif child.tag == f"{TEXT_NS}p":
            blocks.append(f"<p>{_inline_html(child) or '<br>'}</p>")
        elif child.tag not in SKIPPED_TAGS:
            blocks.extend(_block_html(child))
    return blocks


def _odt_html(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        _check_unpacked_size(archive)
        root = ElementTree.fromstring(archive.read("content.xml"))
    body = root.find(f"{OFFICE_NS}body/{OFFICE_NS}text")
    return "".join(_block_html(body)) if body is not None else ""


CONVERTERS = {".docx": _docx_html, ".odt": _odt_html}


def import_document(filename: str, data: bytes) -> ImportedText:
    path = PurePath(filename)
    converter = CONVERTERS.get(path.suffix.lower())
    if converter is None:
        raise TeleprompterError(t(messages.UNSUPPORTED_FILE))
    if len(data) > MAX_FILE_BYTES:
        raise TeleprompterError(t(messages.FILE_TOO_LARGE))
    try:
        content = converter(data)
    except TeleprompterError:
        raise
    except Exception as exc:
        logger.exception("Failed to import a teleprompter document")
        raise TeleprompterError(t(messages.DAMAGED_FILE)) from exc
    return ImportedText(title=path.stem, content=content)
