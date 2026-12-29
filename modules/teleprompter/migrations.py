from __future__ import annotations

import sqlite3

from core.migrations import Migration, MigrationSet, run_migrations

SCRIPTS: tuple[str, ...] = (
    """
    CREATE TABLE teleprompter_scripts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    CREATE TABLE teleprompter_settings (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        value TEXT NOT NULL
    );
    """,
)

MIGRATIONS: MigrationSet = MigrationSet(
    component="teleprompter",
    migrations=tuple(Migration(number, script=script) for number, script in enumerate(SCRIPTS, start=1)),
)


def migrate(conn: sqlite3.Connection) -> int:
    return run_migrations(conn, MIGRATIONS)
