from __future__ import annotations

import asyncio

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core import system_messages
from core.api.language import LANGUAGE_HEADER, InterfaceLanguageMiddleware
from core.command_ui_metadata import COMMAND_UI_METADATA
from core.config import BASE_DIR
from core.i18n import t
from core.voice.silero_tts import VOICE_OPTIONS


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.add_middleware(InterfaceLanguageMiddleware)

    @app.get("/reply")
    async def reply() -> dict[str, str]:
        return {"text": await asyncio.to_thread(t, system_messages.DONE)}

    return TestClient(app)


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({}, "Готово."),
        ({LANGUAGE_HEADER: "en"}, "Done."),
        ({LANGUAGE_HEADER: "ru"}, "Готово."),
        ({LANGUAGE_HEADER: "xx"}, "Готово."),
    ],
)
def test_reply_follows_the_interface_language(client: TestClient, headers: dict[str, str], expected: str) -> None:
    assert client.get("/reply", headers=headers).json() == {"text": expected}


def test_every_command_button_and_voice_is_translated_in_the_interface() -> None:
    phrases = "".join(
        path.read_text(encoding="utf-8") for path in (BASE_DIR / "frontend/src/i18n/phrases").glob("*.ts")
    )
    labels: set[str] = set()
    for meta in COMMAND_UI_METADATA.values():
        labels.add(meta.label)
        for field in meta.params_schema or ():
            labels.add(field.label)
            labels.update(option for option in field.options or () if not option.isascii())
    labels.update(option.label for option in VOICE_OPTIONS)
    assert [label for label in sorted(labels) if f'"{label}": [' not in phrases] == []
