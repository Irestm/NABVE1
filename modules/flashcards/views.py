from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from modules.flashcards import engine
from modules.flashcards.domain import Card, State
from modules.flashcards.game import Turn
from modules.flashcards.play import Verdict, hints_allowed, is_finished

Direction = Literal["term_to_definition", "definition_to_term"]
TestVerdict = Literal["perfect", "one_mistake", "revise", "failed"]


class WordModel(BaseModel):
    id: int
    term: str
    definition: str


class PairResultModel(BaseModel):
    word: WordModel
    correct: bool


class FeedbackModel(BaseModel):
    verdict: Verdict
    word: WordModel | None
    also: list[str]
    pairs: list[PairResultModel]
    streak: int | None
    stage_passed: bool


class NewDayModel(BaseModel):
    days: int
    filled: int
    text: str
    after_reset: str | None
    achievement_emoji: str | None
    achievement_name: str | None


class MistakeModel(BaseModel):
    given: str | None
    expected: str
    word: WordModel
    disputable: bool


class QuestionModel(BaseModel):
    kind: Literal["choice", "input"]
    direction: Direction
    prompt: str
    options: list[str]
    hint: str | None
    hint_available: bool
    speech_card_id: int | None
    mistake: MistakeModel | None


class CardsView(BaseModel):
    word: WordModel
    flipped: bool
    position: int
    total: int


class LearnView(BaseModel):
    kind: Literal["deep", "review", "reviewin", "study"]
    portion: int
    portions: int
    left: int
    streak: int
    right: int
    wrong: int
    words: int
    problem_run: bool
    problem_words: list[WordModel]
    question: QuestionModel | None


class TestView(BaseModel):
    position: int
    total: int
    score: int
    can_override: bool
    verdict: TestVerdict | None
    missed: list[WordModel]
    question: QuestionModel | None


class TileModel(BaseModel):
    text: str
    done: bool
    selected: bool


class MatchView(BaseModel):
    tiles: list[TileModel]
    pairs_done: int
    pairs_total: int
    mistakes: int
    seconds: float | None


class StudyWordModel(BaseModel):
    text: str
    pair: int | None
    selected: bool


class StudyRoundModel(BaseModel):
    words: list[StudyWordModel]
    translations: list[StudyWordModel]
    ready: bool


class StudyView(BaseModel):
    phase: Literal["match", "write", "done"]
    matched: int
    total: int
    missed: int
    right: int
    wrong: int
    tasks_left: int
    write_total: int
    round: StudyRoundModel | None
    question: QuestionModel | None


class GameModel(BaseModel):
    step: int
    mode: Literal["cards", "learn", "test", "match", "study"]
    variant: Literal["cards", "deep", "review", "reviewin", "test", "match", "study", "general"]
    set_id: int
    title: str
    finished: bool
    percent: int
    cards: CardsView | None = None
    learn: LearnView | None = None
    test: TestView | None = None
    match: MatchView | None = None
    study: StudyView | None = None
    feedback: FeedbackModel | None = None
    new_day: NewDayModel | None = None


def word_model(card: Card) -> WordModel:
    return WordModel(id=card.id, term=card.term, definition=card.definition)


def _words(card_ids: list[int], cards: dict[int, Card]) -> list[WordModel]:
    return [word_model(cards[card_id]) for card_id in card_ids if card_id in cards]


def _task_question(state: State, cards: dict[int, Card]) -> QuestionModel | None:
    current = state["current"]
    if state["finished"] or not current:
        return None
    card = cards[current["card"]]
    forward = current.get("dir", "t2d") == "t2d"
    kind: Literal["choice", "input"] = "choice" if current.get("kind") == "choice" else "input"
    expected = card.definition if forward else card.term
    pending = state["pending"]
    return QuestionModel(
        kind=kind,
        direction="term_to_definition" if forward else "definition_to_term",
        prompt=card.term if forward else card.definition,
        options=current.get("options", []),
        hint=engine.hint_for(expected) if current.get("hint") else None,
        hint_available=kind == "input" and not pending and not current.get("hint") and hints_allowed(state),
        speech_card_id=card.id if forward or pending else None,
        mistake=MistakeModel(
            given=None if pending["given"] == engine.DONT_KNOW else pending["given"],
            expected=pending.get("expected") or expected,
            word=word_model(card),
            disputable=pending.get("disputable", True),
        )
        if pending
        else None,
    )


def _learn_view(state: State, cards: dict[int, Card]) -> LearnView:
    return LearnView(
        kind=state["kind"],
        portion=state["p"] + 1,
        portions=len(state["portions"]),
        left=len(state["queue"]),
        streak=state["streak"],
        right=state["right"],
        wrong=state["wrong"],
        words=state["words"],
        problem_run=state["problem_run"],
        problem_words=_words(engine.problem_words(state), cards) if state["finished"] else [],
        question=_task_question(state, cards),
    )


def _test_question(state: State, cards: dict[int, Card]) -> QuestionModel:
    question = state["questions"][state["idx"]]
    card = cards[question["card"]]
    hinted = state.get("hint_idx") == state["idx"]
    return QuestionModel(
        kind=question["kind"],
        direction="term_to_definition",
        prompt=card.term,
        options=question.get("options", []),
        hint=engine.hint_for(card.definition) if hinted else None,
        hint_available=question["kind"] == "input" and not hinted and hints_allowed(state),
        speech_card_id=card.id,
        mistake=None,
    )


def _test_verdict(mistakes: int) -> TestVerdict:
    if mistakes > engine.TEST_MAX_MISTAKES:
        return "failed"
    if mistakes >= 2:
        return "revise"
    return "one_mistake" if mistakes else "perfect"


def _test_view(state: State, cards: dict[int, Card]) -> TestView:
    finished = engine.test_finished(state)
    last = state["last"]
    return TestView(
        position=state["idx"],
        total=len(state["questions"]),
        score=state["score"],
        can_override=bool(last and not last["ok"] and last["given"] is not None),
        verdict=_test_verdict(len(state["wrong"])) if finished else None,
        missed=_words(state["wrong"], cards) if finished else [],
        question=None if finished else _test_question(state, cards),
    )


def _match_view(state: State) -> MatchView:
    return MatchView(
        tiles=[
            TileModel(text=tile["text"], done=index in state["done"], selected=index == state["selected"])
            for index, tile in enumerate(state["tiles"])
        ],
        pairs_done=len(state["done"]) // 2,
        pairs_total=len(state["tiles"]) // 2,
        mistakes=state["mistakes"],
        seconds=engine.match_seconds(state) if state["finished"] else None,
    )


def _study_round(state: State, cards: dict[int, Card]) -> StudyRoundModel | None:
    current = state["round"]
    if state["phase"] != "match" or not current:
        return None
    selected = tuple(current["sel"] or ())
    owners = {translation: int(word) for word, translation in current["pairs"].items()}
    return StudyRoundModel(
        words=[
            StudyWordModel(
                text=cards[card_id].term, pair=current["pairs"].get(str(index)), selected=selected == ("w", index)
            )
            for index, card_id in enumerate(current["words"])
        ],
        translations=[
            StudyWordModel(text=cards[card_id].definition, pair=owners.get(index), selected=selected == ("r", index))
            for index, card_id in enumerate(current["right"])
        ],
        ready=engine.study_ready(state),
    )


def _study_view(state: State, cards: dict[int, Card]) -> StudyView:
    return StudyView(
        phase=state["phase"],
        matched=state["matched"],
        total=state["total"],
        missed=len(state["misses"]),
        right=state["right"],
        wrong=state["wrong"],
        tasks_left=len(state["tasks"]),
        write_total=state["write_total"],
        round=_study_round(state, cards),
        question=_task_question(state, cards),
    )


def _cards_view(state: State, cards: dict[int, Card]) -> CardsView:
    return CardsView(
        word=word_model(cards[state["order"][state["idx"]]]),
        flipped=state["flipped"],
        position=state["idx"] + 1,
        total=len(state["order"]),
    )


def _percent(state: State) -> int:
    if state["mode"] == "learn":
        return engine.learn_percent(state)
    if state["mode"] == "study":
        return engine.study_percent(state)
    if state["mode"] == "test":
        return state["idx"] * 100 // len(state["questions"])
    if state["mode"] == "match":
        return len(state["done"]) * 100 // len(state["tiles"])
    return (state["idx"] + 1) * 100 // len(state["order"])


def _feedback_model(turn: Turn) -> FeedbackModel | None:
    feedback = turn.feedback
    if feedback is None:
        return None
    word = turn.cards.get(feedback.card_id) if feedback.card_id is not None else None
    return FeedbackModel(
        verdict=feedback.verdict,
        word=word_model(word) if word else None,
        also=list(feedback.also),
        pairs=[
            PairResultModel(word=word_model(turn.cards[pair.card_id]), correct=pair.correct) for pair in feedback.pairs
        ],
        streak=feedback.streak,
        stage_passed=feedback.stage_passed,
    )


def game_model(turn: Turn) -> GameModel:
    state, cards, mode = turn.state, turn.cards, turn.state["mode"]
    return GameModel(
        step=state["step"],
        mode=mode,
        variant=state["variant"],
        set_id=state["set_id"],
        title=state["title"],
        finished=is_finished(state),
        percent=_percent(state),
        cards=_cards_view(state, cards) if mode == "cards" else None,
        learn=_learn_view(state, cards) if mode == "learn" else None,
        test=_test_view(state, cards) if mode == "test" else None,
        match=_match_view(state) if mode == "match" else None,
        study=_study_view(state, cards) if mode == "study" else None,
        feedback=_feedback_model(turn),
        new_day=NewDayModel(**vars(turn.new_day)) if turn.new_day else None,
    )
