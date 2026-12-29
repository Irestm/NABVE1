from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Sequence
from datetime import date, datetime

from core.ports import AbstractRepository
from core.sqlite_connection import inserted_id
from modules.flashcards.domain import LEARN_GOAL, Card, State, StreakRecord, StudySet

LEARNED_SQL = f"(t.times_correct >= {LEARN_GOAL} AND t.times_correct > t.times_wrong)"
PROBLEM_SQL = f"t.times_wrong > 0 AND NOT {LEARNED_SQL}"
CARD_COLUMNS = "t.id, t.term, t.definition, t.times_correct, t.times_wrong, s.lang"
CARD_SOURCE = "flashcard_terms t JOIN flashcard_sets s ON s.id = t.set_id"


def _row_to_card(row: sqlite3.Row) -> Card:
    return Card(
        id=row["id"],
        term=row["term"],
        definition=row["definition"],
        times_correct=row["times_correct"],
        times_wrong=row["times_wrong"],
        lang=row["lang"],
    )


def _row_to_set(row: sqlite3.Row) -> StudySet:
    return StudySet(id=row["id"], title=row["title"], lang=row["lang"])


class SetRepository(AbstractRepository[StudySet, int]):
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, item: StudySet) -> int:
        return self.create(item.title, item.lang)

    def get(self, key: int) -> StudySet | None:
        row = self._conn.execute("SELECT id, title, lang FROM flashcard_sets WHERE id = ?", (key,)).fetchone()
        return _row_to_set(row) if row else None

    def create(self, title: str, lang: str | None = None, carry: dict[str, float] | None = None) -> int:
        cursor = self._conn.execute(
            "INSERT INTO flashcard_sets (title, lang, carry) VALUES (?, ?, ?)",
            (title, lang, json.dumps(carry) if carry else None),
        )
        set_id = inserted_id(cursor)
        self.touch(set_id)
        return set_id

    def touch(self, set_id: int) -> None:
        self._conn.execute(
            "UPDATE flashcard_sets SET touched = (SELECT max(touched) + 1 FROM flashcard_sets) WHERE id = ?", (set_id,)
        )

    def list_all(self) -> list[StudySet]:
        rows = self._conn.execute("SELECT id, title, lang FROM flashcard_sets ORDER BY touched DESC").fetchall()
        return [_row_to_set(row) for row in rows]

    def count(self) -> int:
        return int(self._conn.execute("SELECT count(*) FROM flashcard_sets").fetchone()[0])

    def find_by_title(self, title: str) -> StudySet | None:
        wanted = title.casefold()
        return next((item for item in self.list_all() if item.title.casefold() == wanted), None)

    def set_language(self, set_id: int, lang: str | None) -> None:
        self._conn.execute("UPDATE flashcard_sets SET lang = ? WHERE id = ?", (lang, set_id))

    def delete(self, set_id: int) -> bool:
        return self._conn.execute("DELETE FROM flashcard_sets WHERE id = ?", (set_id,)).rowcount > 0

    def carried(self) -> dict[int, dict[str, float]]:
        rows = self._conn.execute("SELECT id, carry FROM flashcard_sets WHERE carry IS NOT NULL").fetchall()
        return {row["id"]: dict(json.loads(row["carry"])) for row in rows}


class CardRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, set_id: int, pairs: Sequence[tuple[str, str]]) -> None:
        start = self._conn.execute(
            "SELECT COALESCE(max(position) + 1, 0) FROM flashcard_terms WHERE set_id = ?", (set_id,)
        ).fetchone()[0]
        self._conn.executemany(
            "INSERT INTO flashcard_terms (set_id, position, term, definition) VALUES (?, ?, ?, ?)",
            [(set_id, start + index, term, definition) for index, (term, definition) in enumerate(pairs)],
        )

    def _select(self, tail: str, parameters: Sequence[object] = ()) -> list[Card]:
        rows = self._conn.execute(f"SELECT {CARD_COLUMNS} FROM {CARD_SOURCE} {tail}", parameters).fetchall()
        return [_row_to_card(row) for row in rows]

    def for_set(self, set_id: int) -> list[Card]:
        return self._select("WHERE t.set_id = ? ORDER BY t.position", (set_id,))

    def library(self) -> list[Card]:
        return self._select("ORDER BY s.id, t.position")

    def problem(self) -> list[Card]:
        return self._select(f"WHERE {PROBLEM_SQL} ORDER BY t.times_wrong - t.times_correct DESC, s.id, t.position")

    def by_ids(self, ids: Sequence[int]) -> list[Card]:
        order = {card_id: index for index, card_id in enumerate(ids)}
        cards = self._select("WHERE t.id IN (SELECT value FROM json_each(?))", (json.dumps(list(ids)),))
        return sorted(cards, key=lambda card: order[card.id])

    def counts(self) -> dict[int, tuple[int, int]]:
        rows = self._conn.execute(
            f"SELECT t.set_id, count(*) AS total, sum({LEARNED_SQL}) AS learned FROM flashcard_terms t GROUP BY t.set_id"
        ).fetchall()
        return {row["set_id"]: (row["total"], row["learned"]) for row in rows}

    def problem_count(self) -> int:
        return int(self._conn.execute(f"SELECT count(*) FROM flashcard_terms t WHERE {PROBLEM_SQL}").fetchone()[0])

    def other_definitions(self, set_id: int, limit: int = 50) -> list[str]:
        rows = self._conn.execute(
            "SELECT definition FROM flashcard_terms WHERE set_id <> ? ORDER BY random() LIMIT ?", (set_id, limit)
        ).fetchall()
        return [row["definition"] for row in rows]

    def record_answer(self, card_id: int, correct: bool) -> None:
        column = "times_correct" if correct else "times_wrong"
        self._conn.execute(f"UPDATE flashcard_terms SET {column} = {column} + 1 WHERE id = ?", (card_id,))

    def undo_wrong(self, card_id: int) -> None:
        self._conn.execute(
            "UPDATE flashcard_terms SET times_wrong = max(times_wrong - 1, 0), times_correct = times_correct + 1 "
            "WHERE id = ?",
            (card_id,),
        )

    def demote(self, card_id: int) -> None:
        self._conn.execute(
            "UPDATE flashcard_terms SET times_correct = min(times_correct, times_wrong) WHERE id = ?", (card_id,)
        )

    def move(self, card_ids: Iterable[int], set_id: int) -> None:
        self._conn.executemany(
            "UPDATE flashcard_terms SET set_id = ?, position = ? WHERE id = ?",
            [(set_id, position, card_id) for position, card_id in enumerate(card_ids)],
        )


class AttemptRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def start(self, set_id: int, mode: str) -> int:
        cursor = self._conn.execute(
            "INSERT INTO flashcard_attempts (set_id, mode, started_at) VALUES (?, ?, ?)",
            (set_id, mode, datetime.now().isoformat()),
        )
        return inserted_id(cursor)

    def finish(self, attempt_id: int, score: int, total: int) -> None:
        self._conn.execute(
            "UPDATE flashcard_attempts SET finished_at = ?, score = ?, total = ? WHERE id = ?",
            (datetime.now().isoformat(), score, total, attempt_id),
        )

    def best(self, max_test_mistakes: int) -> dict[int, dict[str, float]]:
        rows = self._conn.execute(
            """
            SELECT set_id, mode, max(CAST(score AS REAL) / total) AS best FROM flashcard_attempts
            WHERE finished_at IS NOT NULL AND total > 0 AND NOT (mode = 'test' AND total - score > ?)
            GROUP BY set_id, mode
            """,
            (max_test_mistakes,),
        ).fetchall()
        results: dict[int, dict[str, float]] = {}
        for row in rows:
            results.setdefault(row["set_id"], {})[row["mode"]] = float(row["best"])
        return results


class PausedRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def save(self, set_id: int, state: State, percent: int) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO flashcard_paused (set_id, state, percent) VALUES (?, ?, ?)",
            (set_id, json.dumps(state, ensure_ascii=False), percent),
        )

    def get(self, set_id: int) -> State | None:
        row = self._conn.execute("SELECT state FROM flashcard_paused WHERE set_id = ?", (set_id,)).fetchone()
        return dict(json.loads(row["state"])) if row else None

    def percents(self) -> dict[int, int]:
        rows = self._conn.execute("SELECT set_id, percent FROM flashcard_paused").fetchall()
        return {row["set_id"]: row["percent"] for row in rows}

    def delete(self, set_id: int) -> None:
        self._conn.execute("DELETE FROM flashcard_paused WHERE set_id = ?", (set_id,))


class GameRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def get(self) -> State | None:
        row = self._conn.execute("SELECT state FROM flashcard_game WHERE id = 1").fetchone()
        return dict(json.loads(row["state"])) if row else None

    def save(self, state: State) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO flashcard_game (id, state) VALUES (1, ?)", (json.dumps(state, ensure_ascii=False),)
        )

    def clear(self) -> None:
        self._conn.execute("DELETE FROM flashcard_game")


class StreakRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def get(self) -> StreakRecord:
        row = self._conn.execute("SELECT days, last_day FROM flashcard_streak WHERE id = 1").fetchone()
        return StreakRecord(row["days"], date.fromisoformat(row["last_day"])) if row else StreakRecord()

    def save(self, days: int, last_day: date) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO flashcard_streak (id, days, last_day) VALUES (1, ?, ?)",
            (days, last_day.isoformat()),
        )
