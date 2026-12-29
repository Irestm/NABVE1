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
def test_instruction_with_its_own_phrase_runs_once(
    commands: CommandDispatcher, asked_ai: list[str], monkeypatch: pytest.MonkeyPatch, confirm: bool
) -> None:
    _confirm(monkeypatch, confirm)
    command_id = _create("погода", "text_instruction", instruction="какая погода в Киеве")
    if confirm:
        assert _run(command_id).json()["status"] == "confirmation_required"
        assert asked_ai == []
    body = _run(command_id, approved=confirm).json()
    assert body["message"] == "ответ: какая погода в Киеве"
    assert asked_ai == ["какая погода в Киеве"]


def test_a_link_never_asks_and_opens_through_the_registry(
    commands: CommandDispatcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[str] = []

    class Adapter:
        def open_application(self, target: str) -> bool:
            opened.append(target)
            return True

    _confirm(monkeypatch, True)
    monkeypatch.setattr(registry, "get_os_adapter", Adapter)
    command_id = _create("почта", "open_link", url="https://mail.example")
    assert _run(command_id).json()["status"] == "executed"
    assert opened == ["https://mail.example"]


def test_an_app_that_does_not_start_is_reported(commands: CommandDispatcher, monkeypatch: pytest.MonkeyPatch) -> None:
    class Adapter:
        def open_application(self, _target: str) -> bool:
            return False

    _confirm(monkeypatch, False)
    monkeypatch.setattr(registry, "get_os_adapter", Adapter)
    body = _run(_create("игра", "launch_app", executable_path="/missing")).json()
    assert body["status"] == "failed" and "игра" in body["message"]


def test_a_deleted_command_no_longer_runs(commands: CommandDispatcher, monkeypatch: pytest.MonkeyPatch) -> None:
    _confirm(monkeypatch, False)
    command_id = _create("почта", "open_link", url="https://mail.example")
    assert client.delete(f"{URL}/{command_id}").status_code == 200
    assert _run(command_id).status_code == 404
    assert registry.match("почта") is None


def test_a_command_missing_from_the_dispatcher_is_404(
    commands: CommandDispatcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    _confirm(monkeypatch, False)
    command_id = _create("почта", "open_link", url="https://mail.example")
    commands.unregister(registry.dispatcher_command_name(command_id))
    assert _run(command_id).status_code == 404
