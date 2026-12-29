from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from core.api.deps import get_dispatcher
from core.config import settings
from core.dispatcher import CommandDispatcher
from core.main import app
from core.voice import web_pipeline
from modules.custom_commands import dispatcher as registry
from modules.custom_commands import http_api
from modules.custom_commands.uow import CustomCommandsUnitOfWork

client = TestClient(app, headers={"X-Assistant-Token": settings.api_token})
URL = "/api/custom_commands"


@pytest.fixture
def commands(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[CommandDispatcher]:
    database = tmp_path / "assistant.db"
    monkeypatch.setattr(http_api, "CustomCommandsUnitOfWork", lambda: CustomCommandsUnitOfWork(database))
    monkeypatch.setattr(registry, "CustomCommandsUnitOfWork", lambda: CustomCommandsUnitOfWork(database))
    monkeypatch.setattr(registry, "_registry", None)
    dispatcher = CommandDispatcher()
    registry.register_all_custom_commands(dispatcher)
    app.dependency_overrides[get_dispatcher] = lambda: dispatcher
    yield dispatcher
    app.dependency_overrides.pop(get_dispatcher)


@pytest.fixture
def asked_ai(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    asked: list[str] = []

    async def resolve(text: str, _commands: object) -> tuple[None, str]:
        asked.append(text)
        return None, f"ответ: {text}"

    monkeypatch.setattr(web_pipeline, "interpret", lambda _text, _language: None)
    monkeypatch.setattr(web_pipeline, "match_plugin_command", lambda _text: None)
    monkeypatch.setattr(web_pipeline.command_classifier, "match_system_command", lambda _text: None)
    monkeypatch.setattr(web_pipeline.ai_router, "resolve_free_text", resolve)
    return asked


def _create(phrase: str, action_type: str, **fields: str) -> str:
    response = client.post(URL, data={"trigger_phrase": phrase, "action_type": action_type, **fields})
    assert response.status_code == 200, response.text
    return str(response.json()["id"])


def _run(command_id: str, approved: bool = False) -> Any:
    return client.post(f"{URL}/{command_id}/run", json={"approved": approved, "language": "ru"})


def _confirm(monkeypatch: pytest.MonkeyPatch, value: bool) -> None:
    monkeypatch.setattr(registry, "requires_confirmation", lambda: value)


@pytest.mark.parametrize("confirm", [False, True])
def test_a_chained_instruction_does_not_match_its_own_phrase_again(
    commands: CommandDispatcher, asked_ai: list[str], monkeypatch: pytest.MonkeyPatch, confirm: bool
) -> None:
    _confirm(monkeypatch, confirm)
    command_id = _create("погода", "text_instruction", instruction="скажи какая погода и прочитай последние новости")
    body = _run(command_id, approved=True).json()
    assert asked_ai == ["скажи какая погода", "прочитай последние новости"], body["message"]
