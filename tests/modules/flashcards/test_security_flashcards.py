from __future__ import annotations

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.flashcards import speech
from modules.flashcards.http_api import MAX_ANSWER_CHARS, MAX_TEXT_CHARS, router

ROOT = "/api/flashcards"
SQL_TEXT = "x'); DROP TABLE flashcard_sets;--"
HTML_TEXT = "<img src=x onerror=alert(1)>"


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


@pytest.mark.parametrize("payload", [SQL_TEXT, HTML_TEXT, "*_`[x](tg://user?id=1)"])
def test_hostile_text_is_stored_as_plain_data(client: TestClient, payload: str) -> None:
    created = client.post(f"{ROOT}/sets", json={"title": payload, "text": f"{payload}\t{payload}"})
    assert created.status_code == 200
    details = client.get(f"{ROOT}/sets/{created.json()['set_id']}").json()
    assert details["summary"]["title"] == payload
    assert (details["words"][0]["term"], details["words"][0]["definition"]) == (payload, payload)
    assert len(client.get(f"{ROOT}/sets").json()["sets"]) == 1


@pytest.mark.parametrize("set_id", ["1 OR 1=1", "1;--", "0x1"])
def test_set_id_accepts_only_numbers(client: TestClient, set_id: str) -> None:
    assert client.get(f"{ROOT}/sets/{set_id}").status_code == 422
    assert client.delete(f"{ROOT}/sets/{set_id}").status_code == 422


def test_oversized_text_is_rejected(client: TestClient) -> None:
    text = "x" * (MAX_TEXT_CHARS + 1)
    assert client.post(f"{ROOT}/import", json={"text": text}).status_code == 422
    assert client.post(f"{ROOT}/sets", json={"title": "a", "text": text}).status_code == 422
    answer = {"step": 1, "action": "answer", "text": "x" * (MAX_ANSWER_CHARS + 1)}
    assert client.post(f"{ROOT}/game/actions", json=answer).status_code == 422


def test_remote_speech_sends_only_the_word_to_a_fixed_host(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[httpx.Request] = []

    def fake_get(
        url: str, *, params: dict[str, str], headers: dict[str, str], timeout: httpx.Timeout
    ) -> httpx.Response:
        sent.append(httpx.Request("GET", url, params=params, headers=headers))
        return httpx.Response(200, headers={"content-type": "audio/mpeg"}, content=b"mp3")

    monkeypatch.setattr(speech.httpx, "get", fake_get)
    word = "//evil.test/?a=1&tl=xx#"
    assert speech.fetch_google_mp3(word, "de") == b"mp3"
    url = sent[0].url
    assert (url.scheme, url.host, url.path) == ("https", "translate.google.com", "/translate_tts")
    assert dict(url.params) == {"ie": "UTF-8", "client": "tw-ob", "tl": "de", "q": word}


@pytest.mark.parametrize("lang", speech.LOCAL_LANGUAGES)
def test_local_languages_never_reach_the_remote_service(lang: str) -> None:
    remote_calls: list[str] = []

    def remote(text: str, _lang: str) -> bytes | None:
        remote_calls.append(text)
        return b"mp3"

    assert speech.speak("secret", lang, local=lambda _text, _lang: None, remote=remote) is None
    assert remote_calls == []
