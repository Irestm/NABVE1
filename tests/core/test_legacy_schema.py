from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from core import migrations
from core.legacy_schema import drop_removed_module_tables


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(migrations, "DATA_DIR", tmp_path)
    migrations.reset_cache()


def _tables(db: Path) -> set[str]:
    conn = sqlite3.connect(db)
    names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    conn.close()
    return names


def test_quizlet_tables_are_dropped_and_other_data_kept(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    seed = sqlite3.connect(db)
    seed.execute("CREATE TABLE quizlet_sets (id INTEGER PRIMARY KEY)")
    seed.execute("CREATE TABLE quizlet_terms (id INTEGER PRIMARY KEY, set_id INTEGER REFERENCES quizlet_sets(id))")
    seed.execute(
        "CREATE TABLE quizlet_game_attempts (id INTEGER PRIMARY KEY, set_id INTEGER REFERENCES quizlet_sets(id))"
    )
    seed.execute("INSERT INTO quizlet_game_attempts (set_id) VALUES (99)")
    seed.execute("CREATE TABLE calendar_events (id INTEGER PRIMARY KEY, title TEXT)")
    seed.execute("INSERT INTO calendar_events (title) VALUES ('keep')")
    seed.commit()
    seed.close()

    drop_removed_module_tables(db)

    assert not {name for name in _tables(db) if name.startswith("quizlet_")}
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT title FROM calendar_events").fetchall() == [("keep",)]
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    conn.close()
    assert len(migrations.list_backups("assistant")) == 1


def test_fresh_database_is_fine_and_repeat_is_noop(tmp_path: Path) -> None:
    db = tmp_path / "nested" / "assistant.db"
    drop_removed_module_tables(db)
    drop_removed_module_tables(db)
    assert _tables(db) == {"schema_migrations"}
    assert migrations.list_backups() == []
