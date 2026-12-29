from __future__ import annotations

import sqlite3

from core.migrations import Migration, MigrationSet, run_migrations

SCRIPTS: tuple[str, ...] = (
    """
    CREATE TABLE flashcard_sets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        lang TEXT,
        carry TEXT,
        touched INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE flashcard_terms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        set_id INTEGER NOT NULL REFERENCES flashcard_sets(id) ON DELETE CASCADE,
        position INTEGER NOT NULL,
        term TEXT NOT NULL,
        definition TEXT NOT NULL,
        times_correct INTEGER NOT NULL DEFAULT 0,
        times_wrong INTEGER NOT NULL DEFAULT 0
    );
    CREATE INDEX flashcard_terms_set ON flashcard_terms(set_id, position);
    CREATE TABLE flashcard_attempts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        set_id INTEGER NOT NULL REFERENCES flashcard_sets(id) ON DELETE CASCADE,
        mode TEXT NOT NULL,
        started_at TEXT NOT NULL,
        finished_at TEXT,
        score INTEGER,
        total INTEGER
    );
    CREATE INDEX flashcard_attempts_set ON flashcard_attempts(set_id);
    CREATE TABLE flashcard_paused (
        set_id INTEGER PRIMARY KEY REFERENCES flashcard_sets(id) ON DELETE CASCADE,
        state TEXT NOT NULL,
        percent INTEGER NOT NULL
    );
    CREATE TABLE flashcard_game (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        state TEXT NOT NULL
    );
    CREATE TABLE flashcard_streak (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        days INTEGER NOT NULL,
        last_day TEXT NOT NULL
    );
    """,
)

MIGRATIONS: MigrationSet = MigrationSet(
    component="flashcards",
    migrations=tuple(Migration(number, script=script) for number, script in enumerate(SCRIPTS, start=1)),
)


def migrate(conn: sqlite3.Connection) -> int:
    return run_migrations(conn, MIGRATIONS)
