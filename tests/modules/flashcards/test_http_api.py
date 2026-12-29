from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from core.config import settings
from core.main import app
from modules.flashcards import speech
from modules.flashcards.text import parse_set_blocks

client = TestClient(app, headers={"X-Assistant-Token": settings.api_token})
FRUIT = "apple - яблоко\npear - груша\nplum - слива"


def _create(title: str = "Фрукты", text: str = FRUIT) -> int:
    response = client.post("/api/flashcards/sets", json={"title": title, "text": text})
    assert response.status_code == 200, response.text
    return int(response.json()["set_id"])


def test_set_lifecycle() -> None:
    set_id = _create()
    assert client.post(f"/api/flashcards/sets/{set_id}/terms", json={"text": "fig - инжир"}).json()["added"] == 1
    assert client.put(f"/api/flashcards/sets/{set_id}/language", json={"lang": "sk"}).status_code == 200
    details = client.get(f"/api/flashcards/sets/{set_id}").json()
    assert details["summary"]["total"] == 4 and details["summary"]["lang"] == "sk"
    assert client.get("/api/flashcards/sets").json()["sets"][0]["id"] == set_id
    assert client.delete(f"/api/flashcards/sets/{set_id}").status_code == 200
    assert client.get(f"/api/flashcards/sets/{set_id}").status_code == 404


def test_import_and_merge() -> None:
    imported = client.post("/api/flashcards/import", json={"text": "НАБОР: A\na - б\nНАБОР: B\nc - д"}).json()
    ids = [item["set_id"] for item in imported]
    preview = client.post("/api/flashcards/merge/preview", json={"set_ids": ids}).json()
    assert preview == {"title": "A + B", "total": 2}
    merged = client.post("/api/flashcards/merge", json={"set_ids": ids, "title": "Всё"}).json()["set_id"]
    assert client.get(f"/api/flashcards/sets/{merged}").json()["summary"]["title"] == "Всё"


def test_game_round_trip() -> None:
    set_id = _create()
    assert client.get("/api/flashcards/game").json() is None
    game = client.post("/api/flashcards/game", json={"mode": "review", "set_id": set_id}).json()
    assert game["new_day"]["days"] == 1 and len(game["learn"]["question"]["options"]) == 3
    body = {"step": game["step"], "action": "dont_know"}
    after = client.post("/api/flashcards/game/actions", json=body).json()
    assert after["feedback"]["verdict"] == "wrong" and after["learn"]["question"]["mistake"]["given"] is None
    assert client.post("/api/flashcards/game/actions", json=body).status_code == 409
    wrong = client.post("/api/flashcards/game/actions", json={"step": after["step"], "action": "flip"})
    assert wrong.status_code == 400
    paused = client.post("/api/flashcards/game/pause", json={"step": after["step"]}).json()
    assert paused == {"percent": 0}
    assert client.post(f"/api/flashcards/game/resume/{set_id}").json()["mode"] == "learn"
    assert client.delete("/api/flashcards/game").status_code == 200
    assert client.post("/api/flashcards/game/problem-words").status_code == 404


def test_errors_and_prompt_follow_the_interface_language() -> None:
    headers = {"X-Assistant-Language": "uk"}
    missing = client.get("/api/flashcards/sets/999", headers=headers)
    assert missing.json()["detail"] == "Набір не знайдено"
    assert "НАБІР:" in client.get("/api/flashcards/prompt", headers=headers).json()["text"]


@pytest.mark.parametrize(
    "language, name", [("ru", "НАБОР: X\nЯЗЫК: словацкий (sk)"), ("en", "НАБОР: X\nLANGUAGE: Slovak (sk)")]
)
def test_prompt_format_is_what_the_import_reads(language: str, name: str) -> None:
    text = client.get("/api/flashcards/prompt", headers={"X-Assistant-Language": language}).json()["text"]
    assert name.split("\n")[1] in text and "НАБОР:" in text
    assert parse_set_blocks(f"{name}\njablko - яблоко")[0][3] == "sk"


def test_speech(monkeypatch: pytest.MonkeyPatch) -> None:
    card_id = client.get(f"/api/flashcards/sets/{_create()}").json()["words"][0]["id"]
    monkeypatch.setattr(speech, "speak", lambda text, lang: speech.Speech(text, "audio/wav"))
    assert client.post(f"/api/flashcards/cards/{card_id}/speech").json()["audio_base64"] == "apple"
    monkeypatch.setattr(speech, "speak", lambda text, lang: None)
    assert client.post(f"/api/flashcards/cards/{card_id}/speech").status_code == 503


def test_general_training_without_words_asks_to_add_them() -> None:
    response = client.post("/api/flashcards/game", json={"mode": "general", "set_id": 0})
    assert (response.status_code, response.json()["detail"]) == (400, "Сначала добавьте слова")
