from __future__ import annotations

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pytest

from modules.flashcards import game, library, streak
from modules.flashcards.domain import FlashcardsError, NotFoundError, StaleGameError
from modules.flashcards.play import Action, ActionName
from modules.flashcards.text import (
    MAX_DEFINITION_LEN,
    MAX_TERM_LEN,
    MAX_TERMS,
    MAX_TITLE_LEN,
    judge_answer,
    parse_terms,
)
from modules.flashcards.uow import FlashcardsUnitOfWork
from modules.flashcards.views import game_model
from tests.modules.flashcards.conftest import FRUIT, TODAY, Player


def _lines(count: int, prefix: str = "word") -> str:
    return "\n".join(f"{prefix}{index} - перевод{index}" for index in range(count))


def test_long_and_unicode_text_is_cut_by_characters(player: Player) -> None:
    pairs, bad_lines = parse_terms(f"{'😀' * (MAX_TERM_LEN + 1)} - {'я' * (MAX_DEFINITION_LEN + 1)}")
    assert [(len(term), len(definition)) for term, definition in pairs] == [(MAX_TERM_LEN, MAX_DEFINITION_LEN)]
    assert bad_lines == []
    set_id = player.create("🍎" * (MAX_TITLE_LEN + 1), "naïve café - наивное кафе ☕\n東京 - Токио")
    details = library.set_details(set_id, player.uow_factory)
    assert details.summary.item.title == "🍎" * MAX_TITLE_LEN
    assert [card.definition for card in details.cards] == ["наивное кафе ☕", "Токио"]


def test_the_hundredth_set_is_the_last_one(player: Player) -> None:
    text = "\n".join(f"НАБОР: Набор {index}\na - б" for index in range(library.MAX_SETS + 1))
    imported = library.import_blocks(text, player.uow_factory)
    assert [item.status for item in imported] == ["created"] * library.MAX_SETS + ["limit"]
    with pytest.raises(FlashcardsError):
        player.create()
    extended = library.import_blocks("НАБОР: Набор 0\nв - г\nНАБОР: Лишний\na - б", player.uow_factory)
    assert [item.status for item in extended] == ["extended", "limit"]
    library.delete_set(imported[0].set_id or 0, player.uow_factory)
    assert player.create() > 0


def test_a_full_set_takes_no_more_words(player: Player) -> None:
    set_id = player.create(text=_lines(MAX_TERMS - 1))
    result = library.add_terms(set_id, _lines(2, "extra"), player.uow_factory)
    assert (result.added, result.skipped) == (1, 1)
    assert library.set_details(set_id, player.uow_factory).summary.total == MAX_TERMS


def test_merge_fits_exactly_the_limit(player: Player) -> None:
    first, second = player.create("A", _lines(MAX_TERMS - 1)), player.create("B", _lines(1, "extra"))
    third = player.create("C", _lines(1, "third"))
    with pytest.raises(FlashcardsError):
        library.preview_merge([first, second, third], player.uow_factory)
    merged = library.merge_sets([first, second], None, player.uow_factory)
    assert library.set_details(merged, player.uow_factory).summary.total == MAX_TERMS


def test_simultaneous_requests_play_one_step_once(player: Player) -> None:
    set_id = player.create()
    step = player.start("review", set_id).state["step"]

    def press(_number: int) -> bool:
        try:
            game.act(step, Action("dont_know"), player.env)
        except StaleGameError:
            return False
        return True

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(press, range(8))) == 1
    cards = library.set_details(set_id, player.uow_factory).cards
    assert sum(card.times_wrong for card in cards) == 1


def test_simultaneous_new_sets_are_all_kept(player: Player) -> None:
    library.overview(TODAY, player.uow_factory)
    with ThreadPoolExecutor(6) as pool:
        created = list(pool.map(lambda number: player.create(f"S{number}"), range(6)))
    assert len(set(created)) == len(library.overview(TODAY, player.uow_factory).sets) == 6


def test_an_empty_file_becomes_a_database_and_reopening_keeps_the_words(tmp_path: Path) -> None:
    path = tmp_path / "empty.db"
    path.touch()
    set_id = library.create_set("A", FRUIT, None, lambda: FlashcardsUnitOfWork(path)).set_id
    for _ in range(2):
        with FlashcardsUnitOfWork(path) as uow:
            assert len(uow.cards.for_set(set_id)) == 4
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT component, version FROM schema_migrations").fetchall() == [("flashcards", 1)]


@pytest.mark.parametrize("merge", [False, True])
def test_a_paused_session_goes_away_with_its_set(player: Player, merge: bool) -> None:
    set_id, other = player.create("A"), player.create("B", "fig - инжир\nlime - лайм")
    game.pause(player.start("deep", set_id).state["step"], player.env)
    if merge:
        library.merge_sets([set_id, other], None, player.uow_factory)
    else:
        library.delete_set(set_id, player.uow_factory)
    with pytest.raises(NotFoundError):
        game.resume(set_id, player.env)
    assert [item.paused_percent for item in library.overview(TODAY, player.uow_factory).sets] == [None]


def test_problem_words_game_ends_when_any_set_is_removed(player: Player) -> None:
    first, second = player.create("A"), player.create("B", "fig - инжир\nlime - лайм")
    with player.uow_factory() as uow:
        for card in uow.cards.library():
            uow.cards.record_answer(card.id, False)
        uow.commit()
    turn = player.start("deep", 0)
    assert len(turn.cards) == 6
    library.delete_set(second, player.uow_factory)
    assert game.current(player.env) is None
    with pytest.raises(NotFoundError):
        game.act(turn.state["step"], Action("dont_know"), player.env)
    assert library.set_details(first, player.uow_factory).summary.total == 4


def test_resume_replaces_the_running_game_and_rejects_its_steps(player: Player) -> None:
    first, second = player.create("A"), player.create("B", "fig - инжир\nlime - лайм")
    game.pause(player.start("deep", first).state["step"], player.env)
    old = player.start("cards", second).state["step"]
    assert game.resume(first, player.env).state["step"] > old
    with pytest.raises(StaleGameError):
        game.act(old, Action("next"), player.env)


@pytest.mark.parametrize("mode", ["cards", "test", "match", "general"])
def test_modes_without_a_saved_place_just_close(player: Player, mode: game.GameMode) -> None:
    set_id = player.create()
    assert game.pause(player.start(mode, set_id).state["step"], player.env) is None
    assert game.current(player.env) is None


@pytest.mark.parametrize(
    "mode, names",
    [
        ("cards", ["choose", "answer", "continue", "check"]),
        ("reviewin", ["choose", "flip", "continue", "override", "pick"]),
        ("test", ["continue", "override", "pick", "flip"]),
        ("match", ["answer", "check", "pick"]),
        ("general", ["answer", "dont_know", "hint", "override", "continue", "check", "pick"]),
    ],
)
def test_actions_of_another_mode_are_refused(player: Player, mode: game.GameMode, names: list[ActionName]) -> None:
    before = player.start(mode, player.create())
    for name in names:
        with pytest.raises(FlashcardsError):
            player.act(name)
    after = game.current(player.env)
    assert after is not None and after.state == before.state


def test_test_mode_hint_shows_the_first_letter_once(player: Player) -> None:
    set_id = player.create(text="apple - яблоко")
    player.start("test", set_id)
    player.act("hint")
    question = (view := game_model(player.turn).test) and view.question
    assert question is not None and question.hint == "я" and not question.hint_available


def test_ten_right_answers_in_a_row_are_celebrated(player: Player) -> None:
    player.start("review", player.create(text=_lines(12)))
    streaks = [turn.feedback.streak for turn in (player.answer_right() for _ in range(12)) if turn.feedback]
    assert streaks == [None] * 9 + [10] + [None] * 2


def test_equal_translations_are_interchangeable_in_pairs(player: Player) -> None:
    player.create(text="car - машина\nauto - машина")
    player.start("general")
    for index in range(2):
        player.act("pick", index=index, side="word")
        player.act("pick", index=index, side="translation")
    turn = player.act("check")
    assert turn.feedback is not None and turn.feedback.verdict == "correct"


@pytest.mark.parametrize("day", [date(2026, 12, 31), date(2028, 2, 28), date(2026, 3, 28), date(2026, 10, 24)])
def test_streak_crosses_year_leap_day_and_clock_changes(player: Player, day: date) -> None:
    set_id = player.create()
    player.today = day
    player.start("cards", set_id)
    player.skip_days(1)
    turn = player.start("cards", set_id)
    assert turn.new_day is not None and turn.new_day.days == 2


def test_resuming_counts_for_the_streak(player: Player) -> None:
    set_id = player.create()
    game.pause(player.start("deep", set_id).state["step"], player.env)
    player.skip_days(1)
    new_day = game.resume(set_id, player.env).new_day
    assert new_day is not None and new_day.days == 2


def test_streak_survives_the_clock_set_back_for_a_day(player: Player) -> None:
    set_id = player.create()
    player.start("cards", set_id)
    player.skip_days(-1)
    assert player.start("cards", set_id).new_day is None
    player.skip_days(2)
    turn = player.start("cards", set_id)
    assert turn.new_day is not None and turn.new_day.days == 2


@pytest.mark.parametrize("days", range(1, 131))
def test_every_streak_day_has_a_text(days: int) -> None:
    earned = streak.new_day(days, after_reset=False)
    shown = streak.current(days, TODAY - timedelta(days=1), TODAY)
    assert earned.text and earned.filled == shown.filled and len(shown.achievements) == days // 10


@pytest.mark.parametrize(
    "expected, given, ok, also",
    [
        ("кот", "кит", False, []),
        ("кошка", "кашка", True, []),
        ("кошка", "кашко", False, []),
        ("машина / авто", "авто; машина", True, []),
        ("машина / авто", "авто", True, ["машина"]),
        ("машина / авто", "авто / дом", False, []),
        ("東京", "東京", True, []),
        ("don’t", "don't", True, []),
        ("яблоко", "   ", False, []),
        ("я" * MAX_DEFINITION_LEN, "я" * MAX_DEFINITION_LEN, True, []),
    ],
)
def test_answer_boundaries(expected: str, given: str, ok: bool, also: list[str]) -> None:
    assert judge_answer(expected, given) == (ok, also)


def test_writing_stage_offers_hint_override_and_giving_up(player: Player) -> None:
    set_id = player.create(text="apple - яблоко\npear - груша")
    player.start("study", set_id)
    while player.turn.state["mode"] == "learn":
        player.answer_right()
    swap = frozenset(player.turn.cards)
    player.pair_round(swap)
    player.pair_round(swap)
    player.pair_round()
    assert player.turn.state["phase"] == "write" and len(player.turn.state["tasks"]) == 4
    player.act("hint")
    with pytest.raises(FlashcardsError):
        player.act("hint")
    player.act("dont_know")
    with pytest.raises(FlashcardsError):
        player.act("override")
    player.act("continue")
    assert len(player.turn.state["tasks"]) == 4
    player.answer_wrong()
    turn = player.act("override")
    assert turn.feedback is not None and turn.feedback.verdict == "accepted"
    while not player.turn.state["finished"]:
        player.answer_right()
    assert (player.turn.state["right"], player.turn.state["wrong"]) == (4, 1)
