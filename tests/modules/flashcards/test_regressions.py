from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from core.config import settings
from core.main import app
from modules.flashcards import game, library
from modules.flashcards.play import Action
from modules.flashcards.text import MAX_TERMS, VOICE_LANGUAGES, judge_answer, parse_lang
from tests.modules.flashcards.conftest import Player

client = TestClient(app, headers={"X-Assistant-Token": settings.api_token}, raise_server_exceptions=False)


def test_words_over_the_limit_are_reported_as_skipped(player: Player) -> None:
    text = "\n".join(f"word{index} - перевод{index}" for index in range(MAX_TERMS + 100))
    result = library.create_set("A", text, None, player.uow_factory)
    assert (result.added, result.skipped) == (MAX_TERMS, 100)


def test_repeats_do_not_take_the_place_of_new_words(player: Player) -> None:
    text = "\n".join(["a - б"] * MAX_TERMS + ["c - д"])
    assert library.create_set("A", text, None, player.uow_factory).added == 2


def test_words_of_emoji_are_kept(player: Player) -> None:
    assert library.create_set("A", "🍎 - яблоко\n🍐 - груша", None, player.uow_factory).added == 2


def test_import_keeps_terms_that_differ_only_in_signs(player: Player) -> None:
    imported = library.import_blocks("НАБОР: Языки\nC - Си\nC++ - Си плюс плюс\nC# - Си шарп", player.uow_factory)
    assert imported[0].added == 3


@pytest.mark.parametrize("answer", ["🍎", "+", "...", "%"])
def test_an_answer_of_signs_can_be_typed_exactly(answer: str) -> None:
    assert judge_answer(answer, answer)[0]


def test_match_accepts_either_tile_with_the_same_text(player: Player) -> None:
    tiles = player.start("match", player.create(text="car - машина\nauto - машина")).state["tiles"]
    word = next(index for index, tile in enumerate(tiles) if tile["text"] == "car")
    other = next(
        index for index, tile in enumerate(tiles) if tile["text"] == "машина" and tile["pair"] != tiles[word]["pair"]
    )
    player.act("pick", index=word)
    turn = player.act("pick", index=other)
    assert turn.feedback is not None and turn.feedback.verdict == "correct"


def test_choice_never_offers_two_right_translations(player: Player) -> None:
    player.start("review", player.create(text="bank - банк\nbank - берег\ncat - кот"))
    while player.turn.cards[player.turn.state["current"]["card"]].term != "bank":
        player.answer_right()
    assert not {"банк", "берег"} <= set(player.turn.state["current"]["options"])


@pytest.mark.parametrize("raw", ["английский (gb)", "English (US)", "португальский (pt)", "белорусский", "no"])
def test_import_never_stores_an_unsupported_language(raw: str) -> None:
    assert parse_lang(raw) in (None, "en") and "en" in VOICE_LANGUAGES


def test_a_word_named_language_stays_a_word(player: Player) -> None:
    text = "НАБОР: A\nЯЗЫК: словацкий (sk)\nслово: slovo\nязык: jazyk"
    set_id = library.import_blocks(text, player.uow_factory)[0].set_id or 0
    details = library.set_details(set_id, player.uow_factory)
    assert details.summary.item.lang == "sk" and details.summary.total == 2


def test_playing_an_open_game_every_day_keeps_the_streak(player: Player) -> None:
    player.start("cards", player.create())
    for day in range(2, 8):
        player.skip_days(1)
        first = game.act(player.turn.state["step"], Action("next"), player.env)
        player.turn = game.act(first.state["step"], Action("next"), player.env)
        assert first.new_day is not None and first.new_day.days == day
        assert player.turn.new_day is None
    assert library.overview(player.today, player.uow_factory).streak.days == 7


def test_a_huge_set_id_is_not_a_server_error() -> None:
    assert client.get(f"/api/flashcards/sets/{2**63}").status_code in (404, 422)


def test_half_of_an_emoji_in_a_title_is_not_a_server_error() -> None:
    body = b'{"title": "\\ud83d", "text": "a - b"}'
    response = client.post("/api/flashcards/sets", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code < 500
