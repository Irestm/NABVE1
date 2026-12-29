from __future__ import annotations

import random
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Literal

from core.i18n import t
from modules.flashcards import engine, messages, streak
from modules.flashcards.domain import (
    PROBLEM_SET_ID,
    Card,
    FlashcardsError,
    NotFoundError,
    StaleGameError,
    State,
)
from modules.flashcards.library import UowFactory, require_set
from modules.flashcards.play import Action, Feedback, is_finished, play, score
from modules.flashcards.uow import FlashcardsUnitOfWork

GameMode = Literal["cards", "deep", "review", "reviewin", "test", "match", "study", "general"]


@dataclass(frozen=True)
class Turn:
    state: State
    cards: dict[int, Card]
    feedback: Feedback | None = None
    new_day: streak.NewDay | None = None


@dataclass(frozen=True)
class GameEnvironment:
    uow_factory: UowFactory = FlashcardsUnitOfWork
    rng: random.Random = field(default_factory=random.Random)
    clock: Callable[[], float] = time.time
    today: Callable[[], date] = date.today


DEFAULT_ENVIRONMENT = GameEnvironment()


def _deck(uow: FlashcardsUnitOfWork, state: State) -> dict[int, Card]:
    pool = state.get("pool")
    cards = uow.cards.by_ids(pool) if pool is not None else uow.cards.for_set(state["set_id"])
    return {card.id: card for card in cards}


def _start_state(
    uow: FlashcardsUnitOfWork, mode: GameMode, set_id: int, cards: list[Card], env: GameEnvironment, only: list[int]
) -> State:
    if mode in ("match", "study", "general") and len(cards) < 2:
        raise FlashcardsError(t(messages.TWO_TERMS_NEEDED))
    if mode == "cards":
        return engine.start_flashcards(set_id, cards, env.rng)
    if mode == "match":
        return engine.start_match(set_id, cards, env.rng, env.clock())
    if mode == "general":
        return {**engine.start_study(set_id, cards, env.rng), "general": True}
    extra = uow.cards.other_definitions(set_id)
    if mode == "test":
        return engine.start_test(set_id, cards, env.rng, extra)
    state = engine.start_learn(set_id, cards, mode, env.rng, extra, only or None)
    if state["finished"]:
        if mode != "study":
            raise FlashcardsError(t(messages.TWO_TRANSLATIONS_NEEDED))
        state = engine.start_study(set_id, cards, env.rng)
    uow.paused.delete(set_id)
    return state


def _tick_streak(uow: FlashcardsUnitOfWork, today: date) -> streak.NewDay | None:
    record = uow.streak.get()
    days, is_new_day, after_reset = streak.advance(record.days, record.last_day, today)
    if not is_new_day:
        return None
    uow.streak.save(days, today)
    return streak.new_day(days, after_reset)


def _begin(
    uow: FlashcardsUnitOfWork,
    mode: GameMode,
    set_id: int,
    title: str,
    cards: list[Card],
    env: GameEnvironment,
    only: list[int],
) -> Turn:
    if not cards:
        raise FlashcardsError(t(messages.NO_CARDS))
    state = _start_state(uow, mode, set_id, cards, env, only)
    state["title"] = title
    state["variant"] = mode
    state["step"] = _next_step(uow, env)
    if set_id == PROBLEM_SET_ID:
        state["pool"] = [card.id for card in cards]
        state["attempt"] = None
    else:
        state["attempt"] = uow.attempts.start(set_id, state["mode"])
    new_day = _tick_streak(uow, env.today())
    uow.game.save(state)
    uow.commit()
    return Turn(state=state, cards={card.id: card for card in cards}, new_day=new_day)


def _next_step(uow: FlashcardsUnitOfWork, env: GameEnvironment) -> int:
    active = uow.game.get()
    return max(int(env.clock() * 1000), active["step"] + 1 if active is not None else 1)


def start(mode: GameMode, set_id: int, env: GameEnvironment = DEFAULT_ENVIRONMENT) -> Turn:
    with env.uow_factory() as uow:
        uow.lock()
        if mode == "general":
            cards = uow.cards.library()
            if not cards:
                raise FlashcardsError(t(messages.NO_WORDS_YET))
            return _begin(uow, mode, PROBLEM_SET_ID, t(messages.GENERAL_TITLE), cards, env, [])
        if set_id == PROBLEM_SET_ID:
            return _begin(uow, mode, set_id, t(messages.PROBLEM_TITLE), uow.cards.problem(), env, [])
        item = require_set(uow, set_id)
        return _begin(uow, mode, set_id, item.title, uow.cards.for_set(set_id), env, [])


def _require_game(uow: FlashcardsUnitOfWork) -> State:
    state = uow.game.get()
    if state is None:
        raise NotFoundError(t(messages.NO_GAME))
    return state


def _require_step(uow: FlashcardsUnitOfWork, step: int) -> State:
    state = _require_game(uow)
    if state["step"] != step:
        raise StaleGameError(t(messages.STALE_GAME))
    return state


def start_problem_words(env: GameEnvironment = DEFAULT_ENVIRONMENT) -> Turn:
    with env.uow_factory() as uow:
        uow.lock()
        state = _require_game(uow)
        words = engine.problem_words(state) if state["mode"] == "learn" and state["finished"] else []
        if not words:
            raise FlashcardsError(t(messages.NO_PROBLEM_WORDS))
        cards = list(_deck(uow, state).values())
        return _begin(uow, "deep", state["set_id"], state["title"], cards, env, words)


def resume(set_id: int, env: GameEnvironment = DEFAULT_ENVIRONMENT) -> Turn:
    with env.uow_factory() as uow:
        uow.lock()
        require_set(uow, set_id)
        paused = uow.paused.get(set_id)
        if paused is None:
            raise NotFoundError(t(messages.NO_PAUSED))
        cards = _deck(uow, paused)
        state = engine.learn_resume(paused, cards, env.rng)
        state["step"] = _next_step(uow, env)
        new_day = _tick_streak(uow, env.today())
        uow.game.save(state)
        uow.commit()
        return Turn(state=state, cards=cards, new_day=new_day)


def current(env: GameEnvironment = DEFAULT_ENVIRONMENT) -> Turn | None:
    with env.uow_factory() as uow:
        state = uow.game.get()
        return Turn(state=state, cards=_deck(uow, state)) if state is not None else None


def _apply_effects(uow: FlashcardsUnitOfWork, effects: list[tuple[int, str]]) -> None:
    for card_id, effect in effects:
        if effect == "undo_wrong":
            uow.cards.undo_wrong(card_id)
        elif effect == "demote":
            uow.cards.demote(card_id)
        else:
            uow.cards.record_answer(card_id, effect == "correct")


def _study_after_learn(uow: FlashcardsUnitOfWork, state: State, cards: dict[int, Card], env: GameEnvironment) -> State:
    if state["attempt"]:
        uow.attempts.finish(state["attempt"], *score(state))
    following = engine.start_study(state["set_id"], list(cards.values()), env.rng)
    for key in ("title", "variant", "pool"):
        if key in state:
            following[key] = state[key]
    following["attempt"] = uow.attempts.start(state["set_id"], "study") if state["attempt"] else None
    return following


def _settle(uow: FlashcardsUnitOfWork, state: State) -> State:
    if not is_finished(state):
        return state
    attempt = state.get("attempt") or state.get("closed_attempt")
    if attempt:
        uow.attempts.finish(attempt, *score(state))
    return {**state, "attempt": None, "closed_attempt": attempt}


def act(step: int, action: Action, env: GameEnvironment = DEFAULT_ENVIRONMENT) -> Turn:
    with env.uow_factory() as uow:
        uow.lock()
        state = _require_step(uow, step)
        cards = _deck(uow, state)
        outcome = play(state, action, cards, env.rng, env.clock())
        _apply_effects(uow, [(card_id, effect) for card_id, effect in outcome.effects])
        after, feedback = outcome.state, outcome.feedback
        if after["mode"] == "learn" and after["fire"]:
            after = {**after, "fire": False}
            feedback = replace(feedback, streak=after["streak"]) if feedback else None
        if after["mode"] == "learn" and after["kind"] == "study" and after["finished"]:
            after = _study_after_learn(uow, after, cards, env)
            feedback = replace(feedback, stage_passed=True) if feedback else None
        after = {**_settle(uow, after), "step": step + 1}
        new_day = _tick_streak(uow, env.today())
        uow.game.save(after)
        uow.commit()
        return Turn(state=after, cards=cards, feedback=feedback, new_day=new_day)


def pause(step: int, env: GameEnvironment = DEFAULT_ENVIRONMENT) -> int | None:
    with env.uow_factory() as uow:
        uow.lock()
        state = _require_step(uow, step)
        percent: int | None = None
        if state["mode"] == "learn" and not state["finished"] and state["set_id"] != PROBLEM_SET_ID:
            percent = engine.learn_percent(state)
            uow.paused.save(state["set_id"], state, percent)
        uow.game.clear()
        uow.commit()
        return percent


def stop(env: GameEnvironment = DEFAULT_ENVIRONMENT) -> None:
    with env.uow_factory() as uow:
        uow.game.clear()
        uow.commit()
