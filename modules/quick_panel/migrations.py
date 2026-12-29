from __future__ import annotations

import sqlite3

from core.migrations import Migration, MigrationSet, run_migrations

SCRIPTS: tuple[str, ...] = (
    """
    CREATE TABLE quick_panel_pins (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        icon TEXT,
        position INTEGER NOT NULL
    );
    """,
)

MIGRATIONS: MigrationSet = MigrationSet(
    component="quick_panel",
    migrations=tuple(Migration(number, script=script) for number, script in enumerate(SCRIPTS, start=1)),
)


def migrate(conn: sqlite3.Connection) -> int:
    return run_migrations(conn, MIGRATIONS)
