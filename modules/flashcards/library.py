from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Literal

from core.i18n import t
from modules.flashcards import engine, messages, streak
from modules.flashcards.domain import PROBLEM_SET_ID, Card, FlashcardsError, NotFoundError, StudySet
from modules.flashcards.text import (
    MAX_TERMS,
    VOICE_LANGUAGES,
    clean_title,
    identity,
    parse_set_blocks,
    parse_terms,
)
from modules.flashcards.uow import FlashcardsUnitOfWork

MAX_SETS = 100

UowFactory = Callable[[], FlashcardsUnitOfWork]
ImportStatus = Literal["created", "extended", "limit"]


@dataclass(frozen=True)
class SetSummary:
    item: StudySet
    total: int
    learned: int
    percent: int
    paused_percent: int | None


@dataclass(frozen=True)
class Overview:
    sets: list[SetSummary]
    problem_count: int
    streak: streak.Streak


@dataclass(frozen=True)
class SetDetails:
    summary: SetSummary
    parts: dict[str, int]
    cards: list[Card]


@dataclass(frozen=True)
class AddResult:
    set_id: int
    added: int
    skipped: int
    bad_lines: list[int]


@dataclass(frozen=True)
class ImportedSet:
    title: str
    status: ImportStatus
    set_id: int | None
    added: int
    skipped: int
    bad_lines: int


@dataclass(frozen=True)
class MergePlan:
    title: str
    card_ids: list[int]
    carry: dict[str, float]
    lang: str | None


def require_set(uow: FlashcardsUnitOfWork, set_id: int) -> StudySet:
    item = uow.sets.get(set_id)
    if item is None:
        raise NotFoundError(t(messages.SET_NOT_FOUND))
    return item


def _best_results(uow: FlashcardsUnitOfWork) -> dict[int, dict[str, float]]:
    results = uow.attempts.best(engine.TEST_MAX_MISTAKES)
    for set_id, carry in uow.sets.carried().items():
        modes = results.setdefault(set_id, {})
        for mode, value in carry.items():
            modes[mode] = max(modes.get(mode, 0.0), value)
    return results


def overview(today: date | None = None, uow_factory: UowFactory = FlashcardsUnitOfWork) -> Overview:
    with uow_factory() as uow:
        best = _best_results(uow)
        paused = uow.paused.percents()
        counts = uow.cards.counts()
        summaries = []
        for item in uow.sets.list_all():
            total, learned = counts.get(item.id, (0, 0))
            summaries.append(
                SetSummary(
                    item=item,
                    total=total,
                    learned=learned,
                    percent=engine.completion_percent(learned, total, best.get(item.id, {})),
                    paused_percent=paused.get(item.id),
                )
            )
        record = uow.streak.get()
        return Overview(
            sets=summaries,
            problem_count=uow.cards.problem_count(),
            streak=streak.current(record.days, record.last_day, today or date.today()),
        )


def set_details(set_id: int, uow_factory: UowFactory = FlashcardsUnitOfWork) -> SetDetails:
    with uow_factory() as uow:
        if set_id == PROBLEM_SET_ID:
            item = StudySet(id=PROBLEM_SET_ID, title=t(messages.PROBLEM_TITLE))
            cards = uow.cards.problem()
            best: dict[str, float] = {}
        else:
            item = require_set(uow, set_id)
            cards = uow.cards.for_set(set_id)
            best = _best_results(uow).get(set_id, {})
        learned = sum(card.learned for card in cards)
        summary = SetSummary(
            item=item,
            total=len(cards),
            learned=learned,
            percent=engine.completion_percent(learned, len(cards), best),
            paused_percent=uow.paused.percents().get(set_id),
        )
        return SetDetails(summary=summary, parts=engine.completion_parts(learned, len(cards), best), cards=cards)


def _add_pairs(
    uow: FlashcardsUnitOfWork,
    set_id: int,
    pairs: list[tuple[str, str]],
    key: Callable[[str, str], tuple[str, ...]],
) -> int:
    cards = uow.cards.for_set(set_id)
    known = {key(card.term, card.definition) for card in cards}
    room = max(0, MAX_TERMS - len(cards))
    fresh: list[tuple[str, str]] = []
    for term, definition in pairs:
        if len(fresh) == room:
            break
        pair_key = key(term, definition)
        if pair_key[0] and pair_key not in known:
            known.add(pair_key)
            fresh.append((term, definition))
    uow.cards.add(set_id, fresh)
    uow.sets.touch(set_id)
    return len(fresh)


def _pair_key(term: str, definition: str) -> tuple[str, ...]:
    return identity(term), identity(definition)


def _term_key(term: str, definition: str) -> tuple[str, ...]:
    return (identity(term),)


def _require_pairs(text: str) -> tuple[list[tuple[str, str]], list[int]]:
    pairs, bad_lines = parse_terms(text)
    if not pairs:
        raise FlashcardsError(t(messages.NO_PAIRS))
    return pairs, bad_lines


def _check_language(lang: str | None) -> str | None:
    if lang is not None and lang not in VOICE_LANGUAGES:
        raise FlashcardsError(t(messages.UNKNOWN_LANGUAGE))
    return lang


def create_set(
    title: str, text: str, lang: str | None = None, uow_factory: UowFactory = FlashcardsUnitOfWork
) -> AddResult:
    cleaned = clean_title(title)
    if not cleaned:
        raise FlashcardsError(t(messages.TITLE_REQUIRED))
    pairs, bad_lines = _require_pairs(text)
    _check_language(lang)
    with uow_factory() as uow:
        uow.lock()
        if uow.sets.count() >= MAX_SETS:
            raise FlashcardsError(t(messages.TOO_MANY_SETS, limit=MAX_SETS))
        set_id = uow.sets.create(cleaned, lang)
        added = _add_pairs(uow, set_id, pairs, _pair_key)
        uow.commit()
    return AddResult(set_id=set_id, added=added, skipped=len(pairs) - added, bad_lines=bad_lines)


def add_terms(set_id: int, text: str, uow_factory: UowFactory = FlashcardsUnitOfWork) -> AddResult:
    pairs, bad_lines = _require_pairs(text)
    with uow_factory() as uow:
        uow.lock()
        require_set(uow, set_id)
        added = _add_pairs(uow, set_id, pairs, _pair_key)
        uow.commit()
    return AddResult(set_id=set_id, added=added, skipped=len(pairs) - added, bad_lines=bad_lines)


def set_language(set_id: int, lang: str | None, uow_factory: UowFactory = FlashcardsUnitOfWork) -> None:
    _check_language(lang)
    with uow_factory() as uow:
        require_set(uow, set_id)
        uow.sets.set_language(set_id, lang)
        uow.commit()


def _drop_game_using(uow: FlashcardsUnitOfWork, set_ids: list[int]) -> None:
    state = uow.game.get()
    if state is not None and (state["set_id"] in set_ids or state["set_id"] == PROBLEM_SET_ID):
        uow.game.clear()


def delete_set(set_id: int, uow_factory: UowFactory = FlashcardsUnitOfWork) -> None:
    with uow_factory() as uow:
        uow.lock()
        if not uow.sets.delete(set_id):
            raise NotFoundError(t(messages.SET_NOT_FOUND))
        _drop_game_using(uow, [set_id])
        uow.commit()


def import_blocks(text: str, uow_factory: UowFactory = FlashcardsUnitOfWork) -> list[ImportedSet]:
    blocks = parse_set_blocks(text)
    if not blocks:
        raise FlashcardsError(t(messages.NO_BLOCKS))
    imported: list[ImportedSet] = []
    with uow_factory() as uow:
        uow.lock()
        for title, pairs, bad_lines, lang in blocks:
            existing = uow.sets.find_by_title(title)
            if existing is None and uow.sets.count() >= MAX_SETS:
                imported.append(ImportedSet(title, "limit", None, 0, len(pairs), len(bad_lines)))
                continue
            if existing is None:
                set_id = uow.sets.create(title, lang)
            else:
                set_id = existing.id
                if lang:
                    uow.sets.set_language(set_id, lang)
            added = _add_pairs(uow, set_id, pairs, _term_key)
            imported.append(
                ImportedSet(
                    title=title,
                    status="created" if existing is None else "extended",
                    set_id=set_id,
                    added=added,
                    skipped=len(pairs) - added,
                    bad_lines=len(bad_lines),
                )
            )
        uow.commit()
    return imported


def _better_learned(card: Card, other: Card) -> bool:
    return (card.learned, card.times_correct - card.times_wrong) > (
        other.learned,
        other.times_correct - other.times_wrong,
    )


def _merge_plan(uow: FlashcardsUnitOfWork, set_ids: list[int]) -> MergePlan:
    unique = list(dict.fromkeys(set_ids))
    if len(unique) < 2:
        raise FlashcardsError(t(messages.MERGE_MINIMUM))
    items = [require_set(uow, set_id) for set_id in unique]
    best = _best_results(uow)
    parts: list[dict[str, int]] = []
    chosen: dict[tuple[str, ...], Card] = {}
    for item in items:
        deck = uow.cards.for_set(item.id)
        parts.append(engine.completion_parts(sum(card.learned for card in deck), len(deck), best.get(item.id, {})))
        for card in deck:
            key = _pair_key(card.term, card.definition)
            kept = chosen.get(key)
            if kept is None or _better_learned(card, kept):
                chosen[key] = card
    if len(chosen) > MAX_TERMS:
        raise FlashcardsError(t(messages.TOO_MANY_TERMS, count=len(chosen), limit=MAX_TERMS))
    languages = {item.lang for item in items}
    return MergePlan(
        title=clean_title(" + ".join(item.title for item in items)),
        card_ids=[card.id for card in chosen.values()],
        carry=engine.merge_carry(parts),
        lang=languages.pop() if len(languages) == 1 else None,
    )


def preview_merge(set_ids: list[int], uow_factory: UowFactory = FlashcardsUnitOfWork) -> MergePlan:
    with uow_factory() as uow:
        return _merge_plan(uow, set_ids)


def merge_sets(set_ids: list[int], title: str | None = None, uow_factory: UowFactory = FlashcardsUnitOfWork) -> int:
    with uow_factory() as uow:
        uow.lock()
        plan = _merge_plan(uow, set_ids)
        new_id = uow.sets.create(clean_title(title or "") or plan.title, plan.lang, plan.carry)
        uow.cards.move(plan.card_ids, new_id)
        for set_id in dict.fromkeys(set_ids):
            uow.sets.delete(set_id)
        _drop_game_using(uow, set_ids)
        uow.commit()
        return new_id


def card(card_id: int, uow_factory: UowFactory = FlashcardsUnitOfWork) -> Card:
    with uow_factory() as uow:
        found = uow.cards.by_ids([card_id])
        if not found:
            raise NotFoundError(t(messages.CARD_NOT_FOUND))
        return found[0]
