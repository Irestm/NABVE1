from __future__ import annotations

import pytest

from modules.flashcards import game, library
from modules.flashcards.domain import FlashcardsError, NotFoundError, StaleGameError
from modules.flashcards.play import Action
from modules.flashcards.views import game_model
from tests.modules.flashcards.conftest import TODAY, Player


def _parts(player: Player, set_id: int) -> dict[str, int]:
    return library.set_details(set_id, player.uow_factory).parts


def test_deep_learning_to_the_end_marks_every_word_learned(player: Player) -> None:
    set_id = player.create()
    player.start("deep", set_id)
    while not player.turn.state["finished"]:
        assert player.answer_right().feedback is not None
    assert _parts(player, set_id)["learn"] == 100
    view = game_model(player.turn)
    assert view.finished and view.percent == 100 and view.learn is not None and view.learn.question is None


def test_a_wrong_choice_shows_the_answer_and_waits_for_continue(player: Player) -> None:
    player.start("review", player.create())
    player.answer_wrong()
    view = game_model(player.turn)
    assert view.feedback is not None and view.feedback.verdict == "wrong"
    assert view.learn is not None and view.learn.question is not None
    mistake = view.learn.question.mistake
    assert mistake is not None and mistake.expected == mistake.word.definition and not mistake.disputable
    with pytest.raises(FlashcardsError):
        player.act("override")
    with pytest.raises(FlashcardsError):
        player.answer_right()
    assert player.act("continue").state["pending"] is None


def test_override_takes_the_mistake_back(player: Player) -> None:
    set_id = player.create()
    player.start("reviewin", set_id)
    player.answer_wrong()
    assert library.overview(TODAY, player.uow_factory).problem_count == 1
    turn = player.act("override")
    assert turn.feedback is not None and turn.feedback.verdict == "accepted"
    assert library.overview(TODAY, player.uow_factory).problem_count == 0


def test_question_does_not_reveal_the_answer_until_the_hint(player: Player) -> None:
    player.start("reviewin", player.create())
    while player.turn.state["current"]["dir"] != "d2t":
        player.answer_right()
    before = game_model(player.turn).learn
    assert before is not None and before.question is not None
    assert before.question.speech_card_id is None and before.question.hint is None and before.question.hint_available
    player.act("hint")
    after = game_model(player.turn).learn
    assert after is not None and after.question is not None
    assert after.question.hint == player.expected()[0] and not after.question.hint_available


def test_a_repeated_request_is_not_counted_twice(player: Player) -> None:
    player.start("review", player.create())
    step, answer = player.turn.state["step"], player.turn.state["current"]["answer"]
    game.act(step, Action("choose", answer), player.env)
    with pytest.raises(StaleGameError):
        game.act(step, Action("choose", answer), player.env)
    with player.uow_factory() as uow:
        assert sum(card.times_correct + card.times_wrong for card in uow.cards.library()) == 1


def test_a_step_from_a_stopped_game_does_not_fit_the_next_one(player: Player) -> None:
    set_id = player.create()
    old = player.start("review", set_id).state["step"]
    game.stop(player.env)
    player.now += 1
    player.start("review", set_id)
    with pytest.raises(StaleGameError):
        game.act(old, Action("dont_know"), player.env)


def test_pause_and_resume_keep_the_place(player: Player) -> None:
    set_id = player.create()
    player.start("deep", set_id)
    player.answer_right()
    percent = game.pause(player.turn.state["step"], player.env)
    assert percent == 12 and game.current(player.env) is None
    assert library.overview(TODAY, player.uow_factory).sets[0].paused_percent == 12
    player.turn = game.resume(set_id, player.env)
    while not player.turn.state["finished"]:
        player.answer_right()
    assert library.overview(TODAY, player.uow_factory).sets[0].paused_percent == 12
    player.start("deep", set_id)
    assert library.overview(TODAY, player.uow_factory).sets[0].paused_percent is None


def test_resume_needs_a_paused_session(player: Player) -> None:
    with pytest.raises(NotFoundError):
        game.resume(player.create(), player.env)


def test_typed_mistakes_offer_a_problem_word_session(player: Player) -> None:
    set_id = player.create(text="apple - яблоко")
    player.start("deep", set_id)
    for _ in range(3):
        player.answer_wrong()
        player.act("continue")
    player.answer_right()
    view = game_model(player.turn).learn
    assert view is not None and [word.term for word in view.problem_words] == ["apple"]
    player.turn = game.start_problem_words(player.env)
    assert player.turn.state["problem_run"]
    with pytest.raises(FlashcardsError):
        player.act("hint")


@pytest.mark.parametrize(
    "wrong, verdict, percent", [(0, "perfect", 100), (1, "one_mistake", 83), (2, "revise", 67), (5, "failed", 0)]
)
def test_test_verdict_and_progress(player: Player, wrong: int, verdict: str, percent: int) -> None:
    set_id = player.create(text="\n".join(f"word{index} - перевод{index}" for index in range(6)))
    player.start("test", set_id)
    for index in range(6):
        if index < wrong:
            player.act("dont_know")
            continue
        question = player.turn.state["questions"][index]
        if question["kind"] == "choice":
            player.act("choose", index=question["answer"])
        else:
            player.act("answer", text=player.turn.cards[question["card"]].definition)
    view = game_model(player.turn).test
    assert view is not None and view.verdict == verdict and len(view.missed) == wrong
    assert _parts(player, set_id)["test"] == percent


def test_override_on_the_last_test_answer_updates_the_saved_result(player: Player) -> None:
    set_id = player.create(text="apple - яблоко")
    player.start("test", set_id)
    player.act("answer", text="совсем не то")
    assert _parts(player, set_id)["test"] == 0
    player.act("override")
    assert _parts(player, set_id)["test"] == 100
    with pytest.raises(FlashcardsError):
        player.act("override")


def test_match_counts_time_and_mistakes(player: Player) -> None:
    set_id = player.create(text="apple - яблоко\npear - груша")
    tiles = player.start("match", set_id).state["tiles"]
    pairs = {card_id: [i for i, tile in enumerate(tiles) if tile["pair"] == card_id] for card_id in player.turn.cards}
    first, second = pairs.values()
    player.act("pick", index=first[0])
    turn = player.act("pick", index=second[0])
    assert turn.feedback is not None and turn.feedback.verdict == "wrong"
    player.now += 5
    for index in (*first, *second):
        player.act("pick", index=index)
    view = game_model(player.turn).match
    assert view is not None and view.seconds == 6.0 and view.mistakes == 1
    assert _parts(player, set_id)["match"] == 100


def test_study_goes_through_all_three_stages(player: Player) -> None:
    set_id = player.create()
    player.start("study", set_id)
    while player.turn.state["mode"] == "learn":
        player.answer_right()
    assert player.turn.feedback is not None and player.turn.feedback.stage_passed
    swap = frozenset(list(player.turn.cards)[:2])
    player.pair_round(swap)
    assert player.turn.feedback is not None and [pair.correct for pair in player.turn.feedback.pairs].count(False) == 2
    player.pair_round(swap)
    player.pair_round()
    view = game_model(player.turn).study
    assert view is not None and view.phase == "write" and view.tasks_left == 4
    while not player.turn.state["finished"]:
        player.answer_right()
    final = game_model(player.turn)
    assert final.finished and final.study is not None and final.study.missed == 2


def test_check_waits_for_every_pair(player: Player) -> None:
    player.create()
    player.start("general")
    player.act("pick", index=0, side="word")
    with pytest.raises(FlashcardsError):
        player.act("check")


def test_one_miss_in_the_general_test_makes_a_learned_word_a_problem_one(player: Player) -> None:
    player.create("A", "apple - яблоко\npear - груша")
    player.create("B", "plum - слива\ncherry - вишня")
    with player.uow_factory() as uow:
        for card in uow.cards.library():
            for _ in range(3):
                uow.cards.record_answer(card.id, True)
        uow.commit()
    player.start("general")
    swap = frozenset(list(player.turn.cards)[:2])
    player.pair_round(swap)
    problem = library.set_details(0, player.uow_factory).cards
    assert {card.id for card in problem} == set(swap)


def test_problem_set_game_keeps_its_words_after_they_are_learned(player: Player) -> None:
    player.create()
    with player.uow_factory() as uow:
        for card in uow.cards.library():
            uow.cards.record_answer(card.id, False)
        uow.commit()
    player.start("deep", 0)
    while not player.turn.state["finished"]:
        player.answer_right()
    assert len(player.turn.cards) == 4
    assert library.overview(TODAY, player.uow_factory).problem_count == 0


@pytest.mark.parametrize("mode", ["match", "study", "review"])
def test_modes_that_need_two_words_do_not_start_with_one(player: Player, mode: game.GameMode) -> None:
    set_id = player.create(text="apple - яблоко")
    with pytest.raises(FlashcardsError):
        player.start(mode, set_id)
    assert library.overview(TODAY, player.uow_factory).streak.days == 0
    assert game.current(player.env) is None


def test_deleting_or_merging_a_set_ends_its_game(player: Player) -> None:
    first, second = player.create("A"), player.create("B", "fig - инжир\nlime - лайм")
    player.start("cards", first)
    library.delete_set(second, player.uow_factory)
    assert game.current(player.env) is not None
    library.delete_set(first, player.uow_factory)
    assert game.current(player.env) is None


def test_flashcards_never_finish(player: Player) -> None:
    player.start("cards", player.create())
    for _ in range(4):
        player.act("next")
    view = game_model(player.act("flip"))
    assert view.cards is not None and view.cards.position == 1 and view.cards.flipped and not view.finished


def test_first_training_of_the_day_extends_the_streak_once(player: Player) -> None:
    set_id = player.create()
    first = player.start("cards", set_id)
    assert first.new_day is not None and first.new_day.days == 1
    assert player.start("cards", set_id).new_day is None
    player.skip_days(1)
    second = player.start("cards", set_id).new_day
    assert second is not None and second.days == 2
    player.skip_days(5)
    assert library.overview(player.today, player.uow_factory).streak.status == "none"
    third = player.start("cards", set_id).new_day
    assert third is not None and third.days == 1 and third.after_reset
