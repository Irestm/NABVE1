from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from core.config import settings
from core.dispatcher import CommandDispatcher
from core.main import app
from core.voice import voice_preference, web_pipeline
from core.voice.transcription import TranscriptionResult
from tests.app_state import AppStateSetter

client: TestClient = TestClient(app)
AUTH: dict[str, str] = {"X-Assistant-Token": settings.api_token}
FAKE_WAV: str = "UklGRg=="
TTL_SECONDS: int = 60


class FakeStt:
    def __init__(self) -> None:
        self.text: str = ""
        self.language: str = "ru"
        self.calls: list[str | None] = []
        self.error: Exception | None = None

    def transcribe(self, audio: Any, language: str | None = None) -> TranscriptionResult:
        self.calls.append(language)
        if self.error is not None:
            raise self.error
        return TranscriptionResult(text=self.text, detected_language=self.language, language_probability=0.99)


class Handlers:
    def __init__(self) -> None:
        self.danger_calls: list[dict[str, Any]] = []
        self.safe_calls: list[dict[str, Any]] = []

    async def danger(self, params: dict[str, Any]) -> dict[str, Any]:
        self.danger_calls.append(params)
        return {"message": "Опасное действие выполнено."}

    async def safe(self, params: dict[str, Any]) -> dict[str, Any]:
        self.safe_calls.append(params)
        return {"message": "Готово."}


@pytest.fixture
def stt(monkeypatch: pytest.MonkeyPatch) -> FakeStt:
    fake: FakeStt = FakeStt()

    def fake_decode(data: bytes, suffix: str) -> bytes:
        if not data:
            raise web_pipeline.InvalidAudioError("Uploaded audio file is empty.")
        return data

    monkeypatch.setattr(web_pipeline, "decode_uploaded_audio", fake_decode)
    monkeypatch.setattr(web_pipeline, "_stt", fake)
    monkeypatch.setattr(web_pipeline, "_dictation_stt", fake)
    monkeypatch.setattr(web_pipeline, "synthesize_speech", lambda text, language, speaker=None: FAKE_WAV)
    return fake


@pytest.fixture
def handlers(monkeypatch: pytest.MonkeyPatch, app_state: AppStateSetter) -> Handlers:
    registry: Handlers = Handlers()
    fake_dispatcher: CommandDispatcher = CommandDispatcher(confirmation_ttl_seconds=TTL_SECONDS)
    fake_dispatcher.register("test_danger", registry.danger, dangerous=True)
    fake_dispatcher.register("test_safe", registry.safe)
    app_state("dispatcher", fake_dispatcher)

    async def fake_resolve(
        dispatcher: CommandDispatcher, text: str, input_language: str, response_language: str
    ) -> tuple[str, str | None, str | None]:
        command: str = "test_danger" if "выключи" in text else "test_safe"
        response = await dispatcher.dispatch(command, {"text": text})
        return response.message, response.status.value, response.token

    monkeypatch.setattr(web_pipeline, "_resolve_and_dispatch", fake_resolve)
    return registry


def _dispatcher() -> CommandDispatcher:
    current: CommandDispatcher = app.state.dispatcher
    return current


def _voice_query(stt: FakeStt, text: str, language: str | None = None) -> Any:
    stt.text = text
    data: dict[str, str] = {"language": language} if language else {}
    return client.post("/api/voice/query", files={"audio": ("q.webm", b"audio", "audio/webm")}, data=data, headers=AUTH)


def _voice_confirm(stt: FakeStt, text: str, token: str) -> Any:
    stt.text = text
    return client.post(
        "/api/voice/confirm",
        files={"audio": ("a.webm", b"audio", "audio/webm")},
        data={"token": token},
        headers=AUTH,
    )


def _pending_token(stt: FakeStt) -> str:
    response = _voice_query(stt, "выключи компьютер")
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    assert body["status"] == "confirmation_required"
    token: str = body["token"]
    return token


def test_voice_query_runs_safe_command_and_returns_reply_audio(stt: FakeStt, handlers: Handlers) -> None:
    response = _voice_query(stt, "который час")

    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    assert body["transcribed_text"] == "который час"
    assert body["reply_text"] == "Готово."
    assert body["status"] == "executed"
    assert body["token"] is None
    assert body["audio_wav_base64"] == FAKE_WAV
    assert handlers.safe_calls == [{"text": "который час"}]


def test_voice_query_passes_language_to_stt(stt: FakeStt, handlers: Handlers) -> None:
    _voice_query(stt, "what time is it", language="en")

    assert stt.calls == ["en"]


def test_voice_query_with_dangerous_command_returns_token_and_does_not_execute(
    stt: FakeStt, handlers: Handlers
) -> None:
    token: str = _pending_token(stt)

    assert token
    assert handlers.danger_calls == []


def test_voice_query_with_silence_replies_not_understood_without_dispatch(stt: FakeStt, handlers: Handlers) -> None:
    response = _voice_query(stt, "   ")

    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    assert body["transcribed_text"] == ""
    assert body["reply_text"]
    assert body["status"] is None
    assert handlers.safe_calls == []
    assert handlers.danger_calls == []


def test_voice_query_with_empty_audio_is_400(stt: FakeStt, handlers: Handlers) -> None:
    response = client.post("/api/voice/query", files={"audio": ("q.webm", b"", "audio/webm")}, headers=AUTH)

    assert response.status_code == 400
    assert stt.calls == []


def test_voice_query_without_audio_is_422(stt: FakeStt, handlers: Handlers) -> None:
    response = client.post("/api/voice/query", data={"language": "ru"}, headers=AUTH)

    assert response.status_code == 422


def test_voice_query_unexpected_error_is_500_with_generic_detail(stt: FakeStt, handlers: Handlers) -> None:
    stt.error = RuntimeError("cuda exploded at 0xdeadbeef")

    response = _voice_query(stt, "который час")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal error while processing the voice query."}


def test_voice_confirm_yes_executes_pending_command_once(stt: FakeStt, handlers: Handlers) -> None:
    token: str = _pending_token(stt)

    response = _voice_confirm(stt, "да", token)

    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    assert body["status"] == "executed"
    assert body["transcribed_text"] == "да"
    assert body["audio_wav_base64"] == FAKE_WAV
    assert handlers.danger_calls == [{"text": "выключи компьютер"}]


def test_voice_confirm_no_cancels_and_consumes_token(stt: FakeStt, handlers: Handlers) -> None:
    token: str = _pending_token(stt)

    cancelled = _voice_confirm(stt, "нет", token)
    replay = _voice_confirm(stt, "да", token)

    assert cancelled.json()["status"] == "cancelled"
    assert replay.json()["status"] == "failed"
    assert handlers.danger_calls == []


def test_voice_confirm_replayed_token_is_rejected(stt: FakeStt, handlers: Handlers) -> None:
    token: str = _pending_token(stt)

    first = _voice_confirm(stt, "да", token)
    second = _voice_confirm(stt, "да", token)

    assert first.json()["status"] == "executed"
    assert second.status_code == 200
    assert second.json()["status"] == "failed"
    assert len(handlers.danger_calls) == 1


def test_voice_confirm_unknown_token_is_rejected(stt: FakeStt, handlers: Handlers) -> None:
    _pending_token(stt)

    response = _voice_confirm(stt, "да", "not-a-real-token")

    assert response.status_code == 200
    assert response.json()["status"] == "failed"
    assert handlers.danger_calls == []


def test_voice_confirm_expired_token_is_rejected(stt: FakeStt, handlers: Handlers) -> None:
    token: str = _pending_token(stt)
    _dispatcher()._pending[token].created_at -= TTL_SECONDS + 1

    response = _voice_confirm(stt, "да", token)

    assert response.json()["status"] == "failed"
    assert handlers.danger_calls == []
    assert token not in _dispatcher()._pending


def test_voice_confirm_does_not_resolve_one_token_with_another(stt: FakeStt, handlers: Handlers) -> None:
    first: str = _pending_token(stt)
    second: str = _pending_token(stt)

    _voice_confirm(stt, "нет", first)
    response = _voice_confirm(stt, "да", second)

    assert first != second
    assert response.json()["status"] == "executed"
    assert len(handlers.danger_calls) == 1


def test_voice_confirm_silence_is_treated_as_refusal(stt: FakeStt, handlers: Handlers) -> None:
    token: str = _pending_token(stt)

    response = _voice_confirm(stt, "", token)

    assert response.json()["status"] == "cancelled"
    assert handlers.danger_calls == []


def test_voice_confirm_without_token_is_422(stt: FakeStt, handlers: Handlers) -> None:
    response = client.post("/api/voice/confirm", files={"audio": ("a.webm", b"audio", "audio/webm")}, headers=AUTH)

    assert response.status_code == 422


def test_voice_confirm_with_empty_audio_is_400_and_keeps_token(stt: FakeStt, handlers: Handlers) -> None:
    token: str = _pending_token(stt)

    response = client.post(
        "/api/voice/confirm",
        files={"audio": ("a.webm", b"", "audio/webm")},
        data={"token": token},
        headers=AUTH,
    )

    assert response.status_code == 400
    assert token in _dispatcher()._pending


def test_voice_confirm_stt_crash_is_500_and_keeps_token(stt: FakeStt, handlers: Handlers) -> None:
    token: str = _pending_token(stt)
    stt.error = RuntimeError("boom")

    response = _voice_confirm(stt, "да", token)

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal error while processing the voice confirmation."}
    assert token in _dispatcher()._pending
    assert handlers.danger_calls == []


def test_command_confirm_rejects_replayed_and_expired_tokens(stt: FakeStt, handlers: Handlers) -> None:
    token: str = _pending_token(stt)
    first = client.post("/api/command/confirm", json={"token": token, "approved": True}, headers=AUTH)
    replay = client.post("/api/command/confirm", json={"token": token, "approved": True}, headers=AUTH)
    expired: str = _pending_token(stt)
    _dispatcher()._pending[expired].created_at -= TTL_SECONDS + 1
    late = client.post("/api/command/confirm", json={"token": expired, "approved": True}, headers=AUTH)

    assert first.json()["status"] == "executed"
    assert replay.json()["status"] == "failed"
    assert late.json()["status"] == "failed"
    assert len(handlers.danger_calls) == 1


def test_command_confirm_with_empty_token_is_422(handlers: Handlers) -> None:
    response = client.post("/api/command/confirm", json={"token": "", "approved": True}, headers=AUTH)

    assert response.status_code == 422


@pytest.fixture
def voice_preference_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path: Path = tmp_path / "voice_preference.json"
    monkeypatch.setattr(voice_preference, "_PREFERENCE_PATH", path)
    return path


def test_list_voices_returns_options_and_default_selection(voice_preference_path: Path) -> None:
    response = client.get("/api/voice/voices", headers=AUTH)

    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    speakers: list[str] = [voice["speaker"] for voice in body["voices"]]
    assert "baya" in speakers
    assert body["selected"] in speakers


def test_select_voice_persists_choice(voice_preference_path: Path) -> None:
    response = client.post("/api/voice/voices/select", json={"speaker": "baya"}, headers=AUTH)

    assert response.status_code == 200
    assert response.json()["selected"] == "baya"
    assert '"baya"' in voice_preference_path.read_text(encoding="utf-8")
    assert client.get("/api/voice/voices", headers=AUTH).json()["selected"] == "baya"


def test_select_unknown_voice_is_400_and_writes_nothing(voice_preference_path: Path) -> None:
    response = client.post("/api/voice/voices/select", json={"speaker": "../../etc/passwd"}, headers=AUTH)

    assert response.status_code == 400
    assert not voice_preference_path.exists()


def test_select_voice_with_empty_speaker_is_422(voice_preference_path: Path) -> None:
    response = client.post("/api/voice/voices/select", json={"speaker": ""}, headers=AUTH)

    assert response.status_code == 422
