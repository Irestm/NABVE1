from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from core.config import settings
from core.main import app
from modules.flashcards import speech
from modules.flashcards.http_api import MAX_ANSWER_CHARS, MAX_TEXT_CHARS
from modules.flashcards.library import MAX_SETS

client = TestClient(app, headers={"X-Assistant-Token": settings.api_token})
ROOT = "/api/flashcards"


def _start(mode: str, text: str = "apple - яблоко\npear - груша") -> dict[str, Any]:
    set_id = client.post(f"{ROOT}/sets", json={"title": "Фрукты", "text": text}).json()["set_id"]
    return dict(client.post(f"{ROOT}/game", json={"mode": mode, "set_id": set_id}).json())


@pytest.mark.parametrize("mode", ["cards", "deep", "review", "reviewin", "test", "match", "study", "general"])
def test_every_mode_is_shown_and_restored(mode: str) -> None:
    started = _start(mode)
    assert started["variant"] == mode and started[started["mode"]] is not None
    restored = client.get(f"{ROOT}/game").json()
    assert {**started, "new_day": None} == restored


def test_the_longest_answer_is_accepted_and_a_longer_one_is_not() -> None:
    started = _start("reviewin")
    body = {"step": started["step"], "action": "answer", "text": "😀" * MAX_ANSWER_CHARS + "я"}
    assert client.post(f"{ROOT}/game/actions", json=body).status_code == 422
    body["text"] = "я" * MAX_ANSWER_CHARS
    answered = client.post(f"{ROOT}/game/actions", json=body).json()
    assert answered["feedback"]["verdict"] == "wrong"
    assert len(answered["learn"]["question"]["mistake"]["given"]) == 300


@pytest.mark.parametrize(
    "path, body",
    [
        ("/sets", {"title": "A", "text": "я" * (MAX_TEXT_CHARS + 1)}),
        ("/import", {"text": "я" * (MAX_TEXT_CHARS + 1)}),
        ("/merge", {"set_ids": list(range(MAX_SETS + 1))}),
        ("/game", {"mode": "unknown", "set_id": 1}),
    ],
)
def test_oversized_and_unknown_requests_are_rejected(path: str, body: dict[str, Any]) -> None:
    assert client.post(f"{ROOT}{path}", json=body).status_code == 422


@pytest.mark.parametrize(
    "path, body",
    [
        ("/sets/404/terms", {"text": "a - б"}),
        ("/game", {"mode": "cards", "set_id": 404}),
        ("/merge/preview", {"set_ids": [403, 404]}),
        ("/game/resume/404", None),
        ("/cards/404/speech", None),
        ("/game/pause", {"step": 1}),
    ],
)
def test_missing_things_are_404(path: str, body: dict[str, Any] | None) -> None:
    assert client.post(f"{ROOT}{path}", json=body).status_code == 404


@pytest.mark.parametrize(
    "status, content_type, expected", [(200, "audio/mpeg", b"mp3"), (200, "text/html", None), (429, "audio/mpeg", None)]
)
def test_only_audio_is_taken_from_google(
    monkeypatch: pytest.MonkeyPatch, status: int, content_type: str, expected: bytes | None
) -> None:
    response = SimpleNamespace(status_code=status, headers={"content-type": content_type}, content=b"mp3")
    monkeypatch.setattr(speech.httpx, "get", lambda *_args, **_kwargs: response)
    assert speech.fetch_google_mp3("jablko", "sk") == expected


def test_no_network_means_no_speech(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_args: object, **_kwargs: object) -> None:
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(speech.httpx, "get", fail)
    assert speech.fetch_google_mp3("jablko", "sk") is None
    assert speech.speak("   ", "sk") is None


def test_speech_cache_forgets_the_oldest_word(monkeypatch: pytest.MonkeyPatch) -> None:
    speech._cache.clear()
    monkeypatch.setattr(speech, "CACHE_SIZE", 2)
    asked: list[str] = []

    def remote(text: str, _lang: str) -> bytes | None:
        asked.append(text)
        return b"mp3"

    for word in ("a", "b", "a", "c", "a", "b"):
        speech.speak(word, "sk", remote=remote)
    assert asked == ["a", "b", "c", "b"]
