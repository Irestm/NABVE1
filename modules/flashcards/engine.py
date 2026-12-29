from __future__ import annotations

import random
from typing import Any

from modules.flashcards.domain import Card, State
from modules.flashcards.text import identity, judge_answer

PORTION = 10
FIRE_EVERY = 10
PROBLEM_AFTER = 2
SESSION_LIMIT = 20
MATCH_PAIRS = 6
CHOICES = 4
TEST_MAX_MISTAKES = 4


REVIEW_KINDS = ("review", "reviewin")
LEARN_KINDS = ("deep", *REVIEW_KINDS)


def completion_parts(learned: int, total: int, best: dict[str, float]) -> dict[str, int]:
    return {
        "learn": round(100 * learned / total) if total else 0,
        "test": round(100 * best.get("test", 0)),
        "match": round(100 * min(1.0, best["match"])) if "match" in best else 0,
    }


def merge_carry(parts: list[dict[str, int]]) -> dict[str, float]:
    if not parts:
        return {}
    return {
        mode: round(sum(p[mode] for p in parts) / len(parts) / 100, 4)
        for mode in ("test", "match")
        if any(p[mode] for p in parts)
    }


def completion_percent(learned: int, total: int, best: dict[str, float]) -> int:
    parts = completion_parts(learned, total, best)
    return round(sum(parts.values()) / len(parts)) if total else 0


def _sample(cards: list[Card], rng: random.Random, limit: int = SESSION_LIMIT) -> list[Card]:
    picked = list(cards)
    rng.shuffle(picked)
    return picked[:limit]


def struggling(card: Card) -> bool:
    return card.times_wrong > 0 and not card.learned


def back_loaded(items: list[Any], late: set[Any], rng: random.Random) -> list[Any]:
    others = [x for x in items if x not in late]
    tail = [x for x in items if x in late]
    rng.shuffle(others)
    if not tail or not others:
        rng.shuffle(tail)
        return others + tail
    front = min(len(others), len(items) // 2)
    tail += others[front:]
    rng.shuffle(tail)
    return others[:front] + tail


def _back_half_index(size: int, rng: random.Random) -> int:
    return rng.randint(size // 2, size) if size else 0


def start_flashcards(set_id: int, cards: list[Card], rng: random.Random) -> State:
    order = [c.id for c in cards]
    rng.shuffle(order)
    return {"mode": "cards", "set_id": set_id, "order": order, "idx": 0, "flipped": False}


def flashcards_move(state: State, action: str) -> State:
    s = dict(state)
    if action == "flip":
        s["flipped"] = not s["flipped"]
    elif action == "next":
        s["idx"] = (s["idx"] + 1) % len(s["order"])
        s["flipped"] = False
    elif action == "prev":
        s["idx"] = (s["idx"] - 1) % len(s["order"])
        s["flipped"] = False
    return s


def _right_definitions(card: Card, cards: list[Card]) -> set[str]:
    word = identity(card.term)
    return {other.definition for other in cards if identity(other.term) == word}


def _options(card: Card, cards: dict[int, Card], extra: list[str], rng: random.Random) -> list[str] | None:
    right = _right_definitions(card, list(cards.values()))
    pool = [d for d in dict.fromkeys([c.definition for c in cards.values()] + extra) if d not in right]
    if not pool:
        return None
    options = rng.sample(pool, min(CHOICES - 1, len(pool))) + [card.definition]
    rng.shuffle(options)
    return options


def start_learn(
    set_id: int,
    cards: list[Card],
    kind: str,
    rng: random.Random,
    extra_definitions: list[str] | None = None,
    only: list[int] | None = None,
) -> State:
    pool = [c for c in cards if c.id in set(only)] if only else list(cards)
    if kind in REVIEW_KINDS:
        pool = [c for c in cards if c.times_correct + c.times_wrong > 0] or pool
    by_id = {c.id: c for c in cards}
    pool = [by_id[cid] for cid in back_loaded([c.id for c in pool], {c.id for c in pool if struggling(c)}, rng)]
    extra = list(dict.fromkeys(extra_definitions or []))[:50]
    can_choose = len({c.definition for c in cards} | set(extra)) >= 2
    if kind in ("review", "study"):
        stages = ["choice"] if can_choose else []
    elif kind == "reviewin":
        stages = ["input"]
    else:
        stages = ["choice", "input"] if can_choose else ["input"]
    portions = [[c.id for c in pool[i : i + PORTION]] for i in range(0, len(pool), PORTION)]
    s: State = {
        "mode": "learn",
        "kind": kind,
        "set_id": set_id,
        "portions": portions,
        "p": 0,
        "stages": stages,
        "stage_i": 0,
        "queue": list(portions[0]) if portions and stages else [],
        "current": None,
        "pending": None,
        "streak": 0,
        "right": 0,
        "wrong": 0,
        "words": len(pool),
        "extra": extra,
        "note": None,
        "missed": None,
        "fire": False,
        "finished": not stages,
        "typed_wrong": {},
        "problem_run": bool(only),
        "slipped": [],
    }
    return _learn_next(s, by_id, rng)


def learn_percent(state: State) -> int:
    if state["finished"]:
        return 100
    stages = len(state["stages"])
    total = sum(len(p) for p in state["portions"]) * stages
    if not total:
        return 0
    portion = state["portions"][state["p"]]
    done = (
        sum(len(p) for p in state["portions"][: state["p"]]) * stages
        + state["stage_i"] * len(portion)
        + len(portion)
        - len(set(state["queue"]))
    )
    return max(0, min(99, done * 100 // total))


def learn_resume(state: State, cards: dict[int, Card], rng: random.Random) -> State:
    s = dict(state)
    s["note"], s["missed"], s["fire"] = None, None, False
    if s["finished"] or (s["current"] and s["current"]["card"] in cards):
        return s
    s["pending"] = None
    return _learn_next(s, cards, rng)


def _learn_next(s: State, cards: dict[int, Card], rng: random.Random) -> State:
    s["current"] = None
    while not s["queue"]:
        if s["stage_i"] + 1 < len(s["stages"]):
            s["stage_i"] += 1
        elif s["p"] + 1 < len(s["portions"]):
            s["p"], s["stage_i"] = s["p"] + 1, 0
        else:
            s["finished"] = True
            return s
        s["queue"] = back_loaded(list(s["portions"][s["p"]]), set(s.get("slipped") or []), rng)
    card = cards.get(s["queue"][0])
    if card is None:
        s["queue"] = s["queue"][1:]
        return _learn_next(s, cards, rng)
    options = _options(card, cards, s["extra"], rng) if s["stages"][s["stage_i"]] == "choice" else None
    if options is not None:
        s["current"] = {"card": card.id, "kind": "choice", "options": options, "answer": options.index(card.definition)}
    else:
        s["current"] = {"card": card.id, "kind": "input", "dir": rng.choice(["t2d", "d2t"])}
    return s


def _learn_done_with(s: State, correct: bool, cards: dict[int, Card], rng: random.Random) -> State:
    card_id = s["current"]["card"]
    s["queue"] = s["queue"][1:] + ([] if correct else [card_id])
    return _learn_next(s, cards, rng)


def _typed_miss(s: State, card_id: int, delta: int = 1) -> None:
    misses = dict(s.get("typed_wrong") or {})
    misses[str(card_id)] = max(0, misses.get(str(card_id), 0) + delta)
    s["typed_wrong"] = misses


def problem_words(state: State) -> list[int]:
    return [int(cid) for cid, n in (state.get("typed_wrong") or {}).items() if n > PROBLEM_AFTER]


def _slip(s: State, card_id: int) -> None:
    if card_id not in (s.get("slipped") or []):
        s["slipped"] = [*(s.get("slipped") or []), card_id]


def _count(s: State, correct: bool) -> None:
    s["right" if correct else "wrong"] += 1
    s["streak"] = s["streak"] + 1 if correct else 0
    s["fire"] = correct and s["streak"] % FIRE_EVERY == 0


def learn_choice(state: State, idx: int, cards: dict[int, Card], rng: random.Random) -> tuple[State, bool]:
    s = dict(state)
    cur = s["current"]
    if s["finished"] or not cur or cur["kind"] != "choice" or s["pending"] or not 0 <= idx < len(cur["options"]):
        return state, False
    correct = idx == cur["answer"]
    _count(s, correct)
    if correct:
        s["note"], s["missed"] = "✅ Вірно!", None
        return _learn_done_with(s, True, cards, rng), True
    _slip(s, cur["card"])
    s["pending"] = {
        "given": cur["options"][idx][:300],
        "expected": cur["options"][cur["answer"]],
        "streak": s["streak"],
        "disputable": False,
    }
    return s, False


def learn_expected(state: State, card: Card) -> str:
    pending = state.get("pending") or {}
    if pending.get("expected"):
        return pending["expected"]
    return card.definition if state["current"].get("dir", "t2d") == "t2d" else card.term


def learn_typed(state: State, given: str, cards: dict[int, Card], rng: random.Random) -> tuple[State, bool]:
    s = dict(state)
    cur = s["current"]
    if s["finished"] or not cur or cur["kind"] != "input" or s["pending"]:
        return state, False
    card = cards[cur["card"]]
    correct, also = judge_answer(learn_expected(s, card), given)
    s["fire"] = False
    if correct:
        _count(s, True)
        s["note"], s["missed"], s["also"] = "✅ Вірно!", None, also
        return _learn_done_with(s, True, cards, rng), True
    s["pending"] = {"given": given[:300], "streak": s["streak"]}
    _count(s, False)
    _typed_miss(s, card.id)
    _slip(s, card.id)
    return s, False


def learn_override(state: State, cards: dict[int, Card], rng: random.Random) -> State:
    s = dict(state)
    if not s["pending"] or not s["pending"].get("disputable", True):
        return state
    s["wrong"] -= 1
    s["streak"] = s["pending"]["streak"]
    s["pending"] = None
    _typed_miss(s, s["current"]["card"], -1)
    s["slipped"] = [c for c in (s.get("slipped") or []) if c != s["current"]["card"]]
    _count(s, True)
    s["note"], s["missed"] = "✅ Зараховано", None
    return _learn_done_with(s, True, cards, rng)


DONT_KNOW = "🤷 Не знаю"


def learn_dont_know(state: State, card_id: int, cards: dict[int, Card], rng: random.Random) -> State:
    s = dict(state)
    cur = s["current"]
    if s["finished"] or not cur or s["pending"] or cur["card"] != card_id or card_id not in cards:
        return state
    _count(s, False)
    if cur["kind"] == "input":
        _typed_miss(s, card_id)
    _slip(s, card_id)
    s["pending"] = {"given": DONT_KNOW, "streak": s["streak"], "disputable": False}
    return s


def learn_skip(state: State, cards: dict[int, Card], rng: random.Random) -> State:
    s = dict(state)
    if not s["pending"]:
        return state
    s["pending"] = None
    s["note"], s["missed"] = None, None
    s["fire"] = False
    return _learn_done_with(s, False, cards, rng)


HINT_SHARE = 0.05


def hint_for(expected: str) -> str:
    answer = expected.strip()
    return answer[: max(1, round(len(answer) * HINT_SHARE))]


def learn_hint(state: State) -> State:
    cur = state.get("current")
    if state["finished"] or not cur or cur["kind"] != "input" or state["pending"] or cur.get("hint"):
        return state
    return {**state, "current": {**cur, "hint": True}}


def start_test(set_id: int, cards: list[Card], rng: random.Random, extra_definitions: list[str] | None = None) -> State:
    picked = {c.id: c for c in _sample(cards, rng)}
    pool = [picked[cid] for cid in back_loaded(list(picked), {cid for cid, c in picked.items() if struggling(c)}, rng)]
    own = [c.definition for c in cards]
    questions = []
    for card in pool:
        right = _right_definitions(card, cards)
        wrong = list(dict.fromkeys(d for d in own if d not in right))
        if len(wrong) < CHOICES - 1:
            wrong += [d for d in dict.fromkeys(extra_definitions or []) if d not in right and d not in wrong]
        kind = "choice" if len(wrong) >= CHOICES - 1 and rng.random() < 0.5 else "input"
        q: dict[str, Any] = {"card": card.id, "kind": kind}
        if kind == "choice":
            options = rng.sample(wrong, CHOICES - 1) + [card.definition]
            rng.shuffle(options)
            q["options"], q["answer"] = options, options.index(card.definition)
        questions.append(q)
    return {"mode": "test", "set_id": set_id, "questions": questions, "idx": 0, "score": 0, "wrong": [], "last": None}


def test_answer(state: State, card: Card, given: Any) -> State:
    s = dict(state)
    q = s["questions"][s["idx"]]
    also: list[str] = []
    if q["kind"] == "choice":
        ok = int(given) == q["answer"]
    else:
        ok, also = judge_answer(card.definition, str(given))
    s["score"] += int(ok)
    if not ok:
        s["wrong"] = [*s["wrong"], card.id]
    s["last"] = {"card": card.id, "ok": ok, "given": str(given) if q["kind"] == "input" else None, "also": also}
    s["idx"] += 1
    return s


def test_dont_know(state: State, idx: int) -> State:
    s = dict(state)
    if test_finished(s) or idx != s["idx"]:
        return state
    card_id = s["questions"][idx]["card"]
    s["wrong"] = [*s["wrong"], card_id]
    s["last"] = {"card": card_id, "ok": False, "given": None}
    s["idx"] += 1
    return s


def test_override(state: State) -> State:
    s = dict(state)
    last = s.get("last")
    if not last or last["ok"] or last["given"] is None:
        return s
    s["score"] += 1
    s["wrong"] = [w for w in s["wrong"] if w != last["card"]]
    s["last"] = {**last, "ok": True}
    return s


def test_finished(state: State) -> bool:
    return state["idx"] >= len(state["questions"])


def test_hint(state: State) -> State:
    if test_finished(state) or state["questions"][state["idx"]]["kind"] != "input":
        return state
    return {**state, "hint_idx": state["idx"]}


def start_match(set_id: int, cards: list[Card], rng: random.Random, now: float) -> State:
    pool = _sample(cards, rng, MATCH_PAIRS)
    tiles = [{"text": c.term, "pair": c.id} for c in pool] + [{"text": c.definition, "pair": c.id} for c in pool]
    rng.shuffle(tiles)
    return {
        "mode": "match",
        "set_id": set_id,
        "tiles": tiles,
        "selected": None,
        "done": [],
        "mistakes": 0,
        "started": now,
        "finished": None,
    }


def _pair_equal_tiles(tiles: list[dict[str, Any]], first: int, second: int) -> list[dict[str, Any]]:
    for tile, other in ((first, second), (second, first)):
        pair = tiles[tile]["pair"]
        partner = next(i for i, item in enumerate(tiles) if item["pair"] == pair and i != tile)
        if partner != other and tiles[partner]["text"] == tiles[other]["text"]:
            swapped = list(tiles)
            swapped[partner] = {**tiles[partner], "pair": tiles[other]["pair"]}
            swapped[other] = {**tiles[other], "pair": pair}
            return swapped
    return tiles


def match_pick(state: State, tile: int, now: float) -> State:
    s = dict(state)
    if tile < 0 or tile >= len(s["tiles"]) or tile in s["done"] or s["finished"]:
        return s
    if s["selected"] is None or s["selected"] == tile:
        s["selected"] = None if s["selected"] == tile else tile
        return s
    first = s["selected"]
    s["tiles"] = _pair_equal_tiles(s["tiles"], first, tile)
    if s["tiles"][first]["pair"] == s["tiles"][tile]["pair"]:
        s["done"] = [*s["done"], first, tile]
        if len(s["done"]) == len(s["tiles"]):
            s["finished"] = now
    else:
        s["mistakes"] += 1
    s["selected"] = None
    return s


def match_seconds(state: State) -> float:
    return round((state["finished"] or state["started"]) - state["started"] + state["mistakes"], 1)


STUDY_ROW = 4
STUDY_WRITE_AFTER = 2


def start_study(set_id: int, cards: list[Card], rng: random.Random) -> State:
    queue = back_loaded([c.id for c in cards], {c.id for c in cards if struggling(c)}, rng)
    s: State = {
        "mode": "study",
        "phase": "match",
        "set_id": set_id,
        "queue": queue,
        "total": len(queue),
        "matched": 0,
        "misses": {},
        "rn": 0,
        "round": None,
        "last": None,
        "tasks": [],
        "write_total": 0,
        "current": None,
        "pending": None,
        "right": 0,
        "wrong": 0,
        "finished": False,
    }
    return _study_round(s, {c.id: c for c in cards}, rng)


def _study_round(s: State, cards: dict[int, Card], rng: random.Random) -> State:
    s["queue"] = [cid for cid in s["queue"] if cid in cards]
    if not s["queue"]:
        return _study_write(s, cards, rng)
    words, s["queue"] = s["queue"][:STUDY_ROW], s["queue"][STUDY_ROW:]
    right, seen = list(words), {cards[w].definition for w in words}
    others = [c.id for c in cards.values() if c.id not in words]
    rng.shuffle(others)
    for cid in others:
        if len(right) >= STUDY_ROW:
            break
        if cards[cid].definition not in seen:
            right.append(cid)
            seen.add(cards[cid].definition)
    rng.shuffle(right)
    s["rn"] += 1
    s["round"] = {"words": words, "right": right, "pairs": {}, "sel": None}
    return s


def study_pick(state: State, side: str, idx: int, rn: int) -> State:
    rnd = state.get("round")
    if state["phase"] != "match" or not rnd or rn != state["rn"] or side not in ("w", "r"):
        return state
    if not 0 <= idx < len(rnd["words" if side == "w" else "right"]):
        return state
    r = {**rnd, "pairs": dict(rnd["pairs"])}
    sel = r["sel"]
    if sel and sel[0] == side:
        r["sel"] = None if sel[1] == idx else [side, idx]
    elif sel:
        word, tr = (idx, sel[1]) if side == "w" else (sel[1], idx)
        r["pairs"] = {k: v for k, v in r["pairs"].items() if v != tr}
        r["pairs"][str(word)] = tr
        r["sel"] = None
    else:
        r["sel"] = [side, idx]
    return {**state, "round": r}


def study_ready(state: State) -> bool:
    rnd = state.get("round") or {}
    return bool(rnd) and len(rnd["pairs"]) == len(rnd["words"])


def study_check(state: State, cards: dict[int, Card], rng: random.Random) -> tuple[State, list[tuple[int, bool]]]:
    rnd = state.get("round")
    if state["phase"] != "match" or not rnd or not study_ready(state):
        return state, []
    results: list[tuple[int, bool]] = []
    for i, cid in enumerate(rnd["words"]):
        if cid not in cards:
            continue
        chosen = cards.get(rnd["right"][rnd["pairs"][str(i)]])
        results.append((cid, chosen is not None and chosen.definition == cards[cid].definition))
    s = dict(state)
    misses, queue = dict(s["misses"]), list(s["queue"])
    for cid, ok in results:
        if ok:
            s["matched"] += 1
        else:
            misses[str(cid)] = misses.get(str(cid), 0) + 1
            queue.insert(_back_half_index(len(queue), rng), cid)
    s["misses"], s["queue"] = misses, queue
    s["last"] = [[cid, ok] for cid, ok in results]
    return _study_round(s, cards, rng), results


def study_write_words(state: State) -> list[int]:
    return [int(cid) for cid, n in (state.get("misses") or {}).items() if n >= STUDY_WRITE_AFTER]


def spread_tasks(tasks: list[list[Any]], rng: random.Random) -> list[list[Any]]:
    left = list(tasks)
    out: list[list[Any]] = []
    while left:
        remaining: dict[Any, int] = {}
        for t in left:
            remaining[t[0]] = remaining.get(t[0], 0) + 1
        options = [t for t in left if not out or t[0] != out[-1][0]] or left
        most = max(remaining[t[0]] for t in options)
        pick = rng.choice([t for t in options if remaining[t[0]] == most])
        left.remove(pick)
        out.append(pick)
    return out


def _study_write(s: State, cards: dict[int, Card], rng: random.Random) -> State:
    words = [cid for cid in study_write_words(s) if cid in cards]
    s["round"] = None
    if not words:
        s["phase"], s["finished"], s["current"] = "done", True, None
        return s
    s["phase"] = "write"
    s["tasks"] = spread_tasks([[cid, d] for cid in words for d in ("t2d", "d2t")], rng)
    s["write_total"] = len(s["tasks"])
    return _study_next(s, cards)


def _study_next(s: State, cards: dict[int, Card]) -> State:
    s["tasks"] = [t for t in s["tasks"] if t[0] in cards]
    s["pending"] = None
    if not s["tasks"]:
        s["phase"], s["finished"], s["current"] = "done", True, None
        return s
    cid, direction = s["tasks"][0]
    s["current"] = {"card": cid, "dir": direction}
    return s


def study_expected(state: State, card: Card) -> str:
    return card.definition if state["current"]["dir"] == "t2d" else card.term


def study_percent(state: State) -> int:
    if state["finished"]:
        return 100
    if state["phase"] == "match":
        return min(99, state["matched"] * 100 // max(1, state["total"]))
    total = max(1, state["write_total"])
    return min(99, (total - len(state["tasks"])) * 100 // total)


def _study_live(state: State) -> bool:
    return state["phase"] == "write" and not state["finished"] and bool(state.get("current"))


def study_typed(state: State, given: str, cards: dict[int, Card]) -> tuple[State, bool]:
    if not _study_live(state) or state["pending"]:
        return state, False
    card = cards.get(state["current"]["card"])
    if card is None:
        return _study_next({**state, "tasks": state["tasks"][1:]}, cards), False
    correct, also = judge_answer(study_expected(state, card), given)
    s = dict(state)
    if correct:
        s["right"] += 1
        s["also"] = also
        return _study_next({**s, "tasks": s["tasks"][1:]}, cards), True
    s["wrong"] += 1
    s["pending"] = {"given": given[:300], "disputable": True}
    return s, False


def study_dont_know(state: State, card_id: int) -> State:
    if not _study_live(state) or state["pending"] or state["current"]["card"] != card_id:
        return state
    return {**state, "wrong": state["wrong"] + 1, "pending": {"given": DONT_KNOW, "disputable": False}}


def study_override(state: State, cards: dict[int, Card]) -> State:
    if not _study_live(state) or not (state["pending"] or {}).get("disputable"):
        return state
    s = {**state, "right": state["right"] + 1, "wrong": state["wrong"] - 1, "tasks": state["tasks"][1:]}
    return _study_next(s, cards)


def study_skip(state: State, cards: dict[int, Card], rng: random.Random) -> State:
    if not _study_live(state) or not state["pending"]:
        return state
    task, rest = state["tasks"][0], list(state["tasks"][1:])
    spots = [
        i for i in range(1, len(rest) + 1) if rest[i - 1][0] != task[0] and (i == len(rest) or rest[i][0] != task[0])
    ]
    spots = [i for i in spots if i >= len(rest) // 2] or spots
    rest.insert(rng.choice(spots) if spots else len(rest), task)
    return _study_next({**state, "tasks": rest}, cards)


def study_hint(state: State) -> State:
    if not _study_live(state) or state["pending"] or state["current"].get("hint"):
        return state
    return {**state, "current": {**state["current"], "hint": True}}
