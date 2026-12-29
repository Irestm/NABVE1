from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from core.config import settings
from core.dispatcher import CommandDispatcher
from core.main import app
from core.voice import web_pipeline
from modules.conversation_log import conversation_log
from tests.app_state import AppStateSetter

client: TestClient = TestClient(app)
AUTH: dict[str, str] = {"X-Assistant-Token": settings.api_token}
URL: str = "/api/voice/text_query"


class Recorder:
    def __init__(self) -> None:
        self.resolve_calls: list[tuple[str, str]] = []
        self.executed: list[str] = []
        self.error: Exception | None = None


@pytest.fixture
def recorder(monkeypatch: pytest.MonkeyPatch, app_state: AppStateSetter) -> Recorder:
    state: Recorder = Recorder()

    async def danger(params: dict[str, Any]) -> dict[str, Any]:
        state.executed.append("danger")
        return {"message": "Выключаю."}

    async def safe(params: dict[str, Any]) -> dict[str, Any]:
        state.executed.append("safe")
        return {"message": "Сейчас 12:00."}

    fake_dispatcher: CommandDispatcher = CommandDispatcher(confirmation_ttl_seconds=60)
    fake_dispatcher.register("test_danger", danger, dangerous=True)
    fake_dispatcher.register("test_safe", safe)
    app_state("dispatcher", fake_dispatcher)

    async def fake_resolve(
        dispatcher: CommandDispatcher,
        text: str,
        input_language: str,
        response_language: str,
        *,
        match_custom: bool = True,
    ) -> tuple[str, str | None, str | None]:
        state.resolve_calls.append((text, input_language))
        if state.error is not None:
            raise state.error
        command: str = "test_danger" if "выключи" in text else "test_safe"
        response = await dispatcher.dispatch(command, {})
        return response.message, response.status.value, response.token

    monkeypatch.setattr(web_pipeline, "_resolve_and_dispatch", fake_resolve)

    def no_tts(*args: object, **kwargs: object) -> str:
        raise AssertionError("text_query must not synthesize speech")

    monkeypatch.setattr(web_pipeline, "synthesize_speech", no_tts)
    return state


def test_text_query_dispatches_and_returns_text_only(recorder: Recorder) -> None:
    response = client.post(URL, json={"text": "  который час  ", "language": "ru"}, headers=AUTH)

    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    assert body["transcribed_text"] == "который час"
    assert body["reply_text"] == "Сейчас 12:00."
    assert body["status"] == "executed"
    assert body["token"] is None
    assert body["audio_wav_base64"] is None
    assert recorder.resolve_calls == [("который час", "ru")]
    assert recorder.executed == ["safe"]


def test_text_query_records_both_turns_in_conversation_log(recorder: Recorder) -> None:
    client.post(URL, json={"text": "который час"}, headers=AUTH)

    turns: list[tuple[str, str, str]] = [(turn.role, turn.text, turn.source) for turn in conversation_log.recent(10)]
    assert turns == [("user", "который час", "text"), ("assistant", "Сейчас 12:00.", "text")]


@pytest.mark.parametrize("language,expected", [("en", "ru"), ("uk", "uk"), ("de", "ru"), (None, "ru"), ("RU", "ru")])
def test_text_query_falls_back_to_default_language_for_unsupported_values(
    recorder: Recorder, language: str | None, expected: str
) -> None:
    client.post(URL, json={"text": "привет", "language": language}, headers=AUTH)

    assert recorder.resolve_calls == [("привет", expected)]


def test_text_query_with_dangerous_command_returns_confirmation_token(recorder: Recorder) -> None:
    response = client.post(URL, json={"text": "выключи компьютер"}, headers=AUTH)

    body: dict[str, Any] = response.json()
    assert body["status"] == "confirmation_required"
    assert body["token"]
    assert recorder.executed == []

    confirm = client.post("/api/command/confirm", json={"token": body["token"], "approved": True}, headers=AUTH)
    assert confirm.json()["status"] == "executed"
    assert recorder.executed == ["danger"]


def test_text_query_whitespace_only_replies_not_understood_without_dispatch(recorder: Recorder) -> None:
    response = client.post(URL, json={"text": "   "}, headers=AUTH)

    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    assert body["transcribed_text"] == ""
    assert body["reply_text"]
    assert body["status"] is None
    assert recorder.resolve_calls == []
    assert conversation_log.recent(10) == []


@pytest.mark.parametrize("payload", [{}, {"text": ""}, {"text": None}, {"text": 5}, {"language": "ru"}])
def test_text_query_rejects_invalid_body_with_422(recorder: Recorder, payload: dict[str, Any]) -> None:
    response = client.post(URL, json=payload, headers=AUTH)

    assert response.status_code == 422
    assert recorder.resolve_calls == []


def test_text_query_non_json_body_is_422(recorder: Recorder) -> None:
    response = client.post(URL, content=b"not json", headers={**AUTH, "Content-Type": "application/json"})

    assert response.status_code == 422


def test_text_query_pipeline_error_is_500_with_generic_detail(recorder: Recorder) -> None:
    recorder.error = RuntimeError("provider key sk-secret leaked")

    response = client.post(URL, json={"text": "расскажи анекдот"}, headers=AUTH)

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal error while processing the text query."}
    assert "sk-secret" not in response.text


def test_text_query_requires_auth(recorder: Recorder) -> None:
    response = client.post(URL, json={"text": "который час"})

    assert response.status_code == 401
    assert recorder.resolve_calls == []
