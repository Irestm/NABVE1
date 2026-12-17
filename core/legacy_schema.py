from __future__ import annotations

from pathlib import Path

from core.migrations import Migration, MigrationSet, run_migrations
from core.sqlite_connection import open_connection

MIGRATIONS: MigrationSet = MigrationSet(
    component="legacy_cleanup",
    migrations=(
        Migration(
            1,
            script="""
            DROP TABLE IF EXISTS quizlet_game_attempts;
            DROP TABLE IF EXISTS quizlet_terms;
            DROP TABLE IF EXISTS quizlet_sets;
            """,
        ),
    ),
)


def drop_removed_module_tables(db_path: Path) -> None:
    """Removes tables left in the shared database by modules that no longer
    exist (the Quizlet clone), so foreign-key checks stay clean."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = open_connection(db_path)
    try:
        run_migrations(conn, MIGRATIONS)
    finally:
        conn.close()
