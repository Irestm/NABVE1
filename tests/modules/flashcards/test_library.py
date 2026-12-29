from __future__ import annotations

import pytest

from modules.flashcards import library
from modules.flashcards.domain import FlashcardsError, NotFoundError
from tests.modules.flashcards.conftest import FRUIT, TODAY, Player


def _terms(player: Player, set_id: int) -> list[str]:
    return [card.term for card in library.set_details(set_id, player.uow_factory).cards]


def _record(player: Player, term: str, correct: int = 0, wrong: int = 0) -> None:
    with player.uow_factory() as uow:
        for card in uow.cards.library():
            if card.term == term:
                for _ in range(correct):
                    uow.cards.record_answer(card.id, True)
                for _ in range(wrong):
                    uow.cards.record_answer(card.id, False)
        uow.commit()


def test_create_reports_repeats_and_lines_without_a_separator(player: Player) -> None:
    result = library.create_set("  Мой   набор ", "a - б\nмусор\nA - Б\na - в", None, player.uow_factory)
    assert (result.added, result.skipped, result.bad_lines) == (2, 1, [2])
    details = library.set_details(result.set_id, player.uow_factory)
    assert details.summary.item.title == "Мой набор"
    assert [(card.term, card.definition) for card in details.cards] == [("a", "б"), ("a", "в")]


@pytest.mark.parametrize("title, text, lang", [(" ", FRUIT, None), ("Набор", "без пар", None), ("Набор", FRUIT, "xx")])
def test_create_refuses_bad_input(player: Player, title: str, text: str, lang: str | None) -> None:
    with pytest.raises(FlashcardsError):
        library.create_set(title, text, lang, player.uow_factory)
    assert library.overview(TODAY, player.uow_factory).sets == []


def test_set_and_term_limits(player: Player, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(library, "MAX_SETS", 1)
    monkeypatch.setattr(library, "MAX_TERMS", 5)
    set_id = player.create()
    result = library.add_terms(set_id, "fig - инжир\nlime - лайм", player.uow_factory)
    assert (result.added, result.skipped) == (1, 1)
    with pytest.raises(FlashcardsError):
        player.create("Второй")
    imported = library.import_blocks("НАБОР: Третий\na - б", player.uow_factory)
    assert imported[0].status == "limit" and imported[0].set_id is None


def test_import_creates_then_extends_by_title_ignoring_case(player: Player) -> None:
    first = library.import_blocks("```\nНАБІР: Їжа\nМОВА: словацька (sk)\njablko - яблуко\n```", player.uow_factory)
    second = library.import_blocks("НАБОР: їЖА\njablko - фрукт\nchlieb - хліб\nмусор", player.uow_factory)
    assert first[0].status == "created" and second[0].status == "extended"
    assert second[0].set_id == first[0].set_id
    assert (second[0].added, second[0].skipped, second[0].bad_lines) == (1, 1, 1)
    details = library.set_details(second[0].set_id or 0, player.uow_factory)
    assert details.summary.item.lang == "sk"
    assert [card.term for card in details.cards] == ["jablko", "chlieb"]


def test_import_without_blocks_is_refused(player: Player) -> None:
    with pytest.raises(FlashcardsError):
        library.import_blocks("apple - яблоко", player.uow_factory)


def test_recently_changed_set_comes_first(player: Player) -> None:
    first, second = player.create("Первый"), player.create("Второй")
    assert [item.item.id for item in library.overview(TODAY, player.uow_factory).sets] == [second, first]
    library.add_terms(first, "fig - инжир", player.uow_factory)
    assert [item.item.id for item in library.overview(TODAY, player.uow_factory).sets] == [first, second]


def test_problem_set_gathers_mistakes_until_they_are_learned(player: Player) -> None:
    player.create()
    _record(player, "apple", wrong=1)
    _record(player, "pear", correct=1)
    assert _terms(player, 0) == ["apple"]
    assert library.overview(TODAY, player.uow_factory).problem_count == 1
    _record(player, "apple", correct=2)
    assert _terms(player, 0) == []


def test_merge_keeps_the_better_learned_copy_and_drops_the_sources(player: Player) -> None:
    first = player.create("Один", "apple - яблоко\npear - груша", "en")
    second = player.create("Два", "Apple - Яблоко\npear - грушевый", "en")
    with player.uow_factory() as uow:
        better = uow.cards.for_set(second)[0].id
        uow.cards.record_answer(better, True)
        uow.cards.record_answer(better, True)
        attempt = uow.attempts.start(first, "test")
        uow.attempts.finish(attempt, 2, 2)
        uow.commit()
    plan = library.preview_merge([first, second], player.uow_factory)
    assert plan.title == "Один + Два" and len(plan.card_ids) == 3 and plan.lang == "en"
    merged = library.merge_sets([first, second], None, player.uow_factory)
    details = library.set_details(merged, player.uow_factory)
    assert [(card.id == better, card.definition) for card in details.cards] == [
        (True, "Яблоко"),
        (False, "груша"),
        (False, "грушевый"),
    ]
    assert details.parts == {"learn": 33, "test": 50, "match": 0}
    assert [item.item.id for item in library.overview(TODAY, player.uow_factory).sets] == [merged]


def test_merge_refuses_one_set_an_unknown_one_and_too_many_words(
    player: Player, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second = player.create("Один"), player.create("Два", "fig - инжир")
    with pytest.raises(FlashcardsError):
        library.merge_sets([first, first], None, player.uow_factory)
    with pytest.raises(NotFoundError):
        library.merge_sets([first, 999], None, player.uow_factory)
    monkeypatch.setattr(library, "MAX_TERMS", 4)
    with pytest.raises(FlashcardsError):
        library.merge_sets([first, second], None, player.uow_factory)
    assert len(library.overview(TODAY, player.uow_factory).sets) == 2


def test_deleting_a_set_removes_its_words(player: Player) -> None:
    set_id = player.create()
    library.delete_set(set_id, player.uow_factory)
    with player.uow_factory() as uow:
        assert uow.cards.library() == []
    with pytest.raises(NotFoundError):
        library.delete_set(set_id, player.uow_factory)
