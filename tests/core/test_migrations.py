from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from core import migrations
from core.migrations import Migration, MigrationSet, list_backups, restore_backup, run_migrations
from core.sqlite_connection import open_connection


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(migrations, "DATA_DIR", tmp_path)
    migrations.reset_cache()
    yield
    migrations.reset_cache()


def _add_column_if_missing(conn: sqlite3.Connection) -> None:
    columns = {row[1] for row in conn.execute("PRAGMA table_info(notes)")}
    if "pinned" not in columns:
        conn.execute("ALTER TABLE notes ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0")


NOTES = MigrationSet(
    component="notes",
    migrations=(
        Migration(1, script="CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, body TEXT NOT NULL);"),
        Migration(2, apply=_add_column_if_missing),
    ),
)


def _columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]


def test_fresh_database_reaches_latest_without_backup(tmp_path: Path) -> None:
    conn = open_connection(tmp_path / "a.db")
    assert run_migrations(conn, NOTES) == 2
    assert _columns(conn, "notes") == ["id", "body", "pinned"]
    assert migrations.current_version(conn, NOTES) == 2
    assert list_backups(directory=tmp_path / "backups") == []
    conn.close()


def test_old_schema_is_adopted_without_data_loss_and_backed_up(tmp_path: Path) -> None:
    db = tmp_path / "a.db"
    legacy = sqlite3.connect(db)
    legacy.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT NOT NULL)")
    legacy.execute("INSERT INTO notes (body) VALUES ('keep me')")
    legacy.commit()
    legacy.close()
    conn = open_connection(db)
    run_migrations(conn, NOTES)
    assert conn.execute("SELECT body, pinned FROM notes").fetchall() == [("keep me", 0)]
    backups = list_backups("a")
    assert len(backups) == 1
    restored = sqlite3.connect(backups[0].path)
    assert _columns(restored, "notes") == ["id", "body"]
    restored.close()
    conn.close()


def test_second_run_is_idempotent_and_cached(tmp_path: Path) -> None:
    db = tmp_path / "a.db"
    conn = open_connection(db)
    run_migrations(conn, NOTES)
    migrations.reset_cache()
    run_migrations(conn, NOTES)
    assert conn.execute("SELECT version FROM schema_migrations WHERE component = 'notes'").fetchone() == (2,)
    calls: list[int] = []
    tracking = MigrationSet("notes", (Migration(1, apply=lambda c: calls.append(1)),))
    run_migrations(conn, tracking)
    assert calls == []
    conn.close()


def test_new_step_on_existing_version_applies_only_it(tmp_path: Path) -> None:
    db = tmp_path / "a.db"
    conn = open_connection(db)
    run_migrations(conn, MigrationSet("notes", NOTES.migrations[:1]))
    migrations.reset_cache()
    run_migrations(conn, NOTES)
    assert "pinned" in _columns(conn, "notes")
    assert len(list_backups("a")) == 1
    conn.close()


def test_failed_step_rolls_back_and_keeps_version(tmp_path: Path) -> None:
    db = tmp_path / "a.db"
    conn = open_connection(db)
    run_migrations(conn, MigrationSet("notes", NOTES.migrations[:1]))
    migrations.reset_cache()
    broken = MigrationSet(
        "notes",
        (
            NOTES.migrations[0],
            Migration(2, script="ALTER TABLE notes ADD COLUMN extra TEXT;\nSELECT * FROM missing_table;"),
        ),
    )
    with pytest.raises(sqlite3.OperationalError):
        run_migrations(conn, broken)
    assert "extra" not in _columns(conn, "notes")
    assert migrations.current_version(conn, broken) == 1
    conn.close()


def test_components_sharing_a_file_keep_separate_versions(tmp_path: Path) -> None:
    db = tmp_path / "shared.db"
    other = MigrationSet("tags", (Migration(1, script="CREATE TABLE IF NOT EXISTS tags (name TEXT PRIMARY KEY);"),))
    conn = open_connection(db)
    run_migrations(conn, NOTES)
    run_migrations(conn, other)
    rows = dict(conn.execute("SELECT component, version FROM schema_migrations").fetchall())
    assert rows == {"notes": 2, "tags": 1}
    assert len(list_backups("shared")) == 1
    conn.close()


def test_legacy_version_table_is_adopted(tmp_path: Path) -> None:
    db = tmp_path / "a.db"
    legacy = sqlite3.connect(db)
    legacy.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT NOT NULL, pinned INTEGER)")
    legacy.execute("CREATE TABLE old_version (version INTEGER NOT NULL)")
    legacy.execute("INSERT INTO old_version VALUES (1), (2)")
    legacy.commit()
    legacy.close()
    adopted = MigrationSet("notes", NOTES.migrations, legacy_version_table="old_version")
    conn = open_connection(db)
    assert run_migrations(conn, adopted) == 2
    assert conn.execute("SELECT version FROM schema_migrations").fetchone() == (2,)
    assert list_backups("a") == []
    conn.close()


def test_foreign_keys_are_off_during_migration_and_restored(tmp_path: Path) -> None:
    seen: list[int] = []
    probe = MigrationSet(
        "probe", (Migration(1, apply=lambda c: seen.append(c.execute("PRAGMA foreign_keys").fetchone()[0])),)
    )
    conn = open_connection(tmp_path / "a.db")
    conn.execute("PRAGMA foreign_keys = ON")
    run_migrations(conn, probe)
    assert seen == [0]
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    conn.close()


def test_backups_are_rotated(tmp_path: Path) -> None:
    db = tmp_path / "a.db"
    seed = sqlite3.connect(db)
    seed.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT NOT NULL)")
    seed.commit()
    seed.close()
    for round_number in range(migrations.BACKUP_KEEP + 2):
        migrations.reset_cache()
        step = Migration(round_number + 1, script=f"CREATE TABLE t{round_number} (x INTEGER);")
        growing = MigrationSet(
            "notes",
            (
                *tuple(
                    Migration(n + 1, script=f"CREATE TABLE IF NOT EXISTS t{n} (x INTEGER);")
                    for n in range(round_number)
                ),
                step,
            ),
        )
        conn = open_connection(db)
        run_migrations(conn, growing)
        conn.close()
    assert len(list_backups("a")) == migrations.BACKUP_KEEP


def test_backup_name_uses_path_inside_data_dir(tmp_path: Path) -> None:
    nested = tmp_path / "ai_bridge"
    nested.mkdir()
    db = nested / "state.db"
    seed = sqlite3.connect(db)
    seed.execute("CREATE TABLE state (key TEXT PRIMARY KEY)")
    seed.commit()
    seed.close()
    conn = open_connection(db)
    run_migrations(
        conn, MigrationSet("state", (Migration(1, script="CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY);"),))
    )
    conn.close()
    assert [backup.database for backup in list_backups()] == ["ai_bridge_state"]


def test_restore_backup_brings_old_contents_and_rearms_migrations(tmp_path: Path) -> None:
    db = tmp_path / "a.db"
    seed = sqlite3.connect(db)
    seed.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT NOT NULL)")
    seed.execute("INSERT INTO notes (body) VALUES ('original')")
    seed.commit()
    seed.close()
    conn = open_connection(db)
    run_migrations(conn, NOTES)
    conn.execute("UPDATE notes SET body = 'changed'")
    conn.commit()
    conn.close()
    restore_backup(list_backups("a")[0].path, db)
    conn = open_connection(db)
    assert conn.execute("SELECT body FROM notes").fetchall() == [("original",)]
    run_migrations(conn, NOTES)
    assert "pinned" in _columns(conn, "notes")
    conn.close()


def test_in_memory_database_migrates_without_backup() -> None:
    conn = sqlite3.connect(":memory:")
    assert run_migrations(conn, NOTES) == 2
    assert _columns(conn, "notes") == ["id", "body", "pinned"]
    conn.close()


def test_invalid_sets_are_rejected() -> None:
    with pytest.raises(ValueError):
        MigrationSet("x", (Migration(2, script="SELECT 1;"),))
    with pytest.raises(ValueError):
        Migration(1)
    with pytest.raises(ValueError):
        Migration(1, script="SELECT 1;", apply=lambda c: None)


def test_recreated_file_at_same_path_is_migrated_again(tmp_path: Path) -> None:
    db = tmp_path / "a.db"
    conn = open_connection(db)
    run_migrations(conn, NOTES)
    conn.close()
    for suffix in ("", "-wal", "-shm"):
        Path(f"{db}{suffix}").unlink(missing_ok=True)
    conn = open_connection(db)
    run_migrations(conn, NOTES)
    assert _columns(conn, "notes") == ["id", "body", "pinned"]
    conn.close()


def test_only_new_dangling_references_are_reported(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    db = tmp_path / "a.db"
    seed = sqlite3.connect(db)
    seed.execute("CREATE TABLE parent (id INTEGER PRIMARY KEY)")
    seed.execute("CREATE TABLE child (parent_id INTEGER REFERENCES parent(id))")
    seed.execute("INSERT INTO child VALUES (42)")
    seed.commit()
    seed.close()
    conn = open_connection(db)
    with caplog.at_level("WARNING", logger="core.migrations"):
        run_migrations(conn, NOTES)
    assert "dangling" not in caplog.text
    orphaning = MigrationSet("orphans", (Migration(1, script="INSERT INTO child VALUES (7);"),))
    with caplog.at_level("WARNING", logger="core.migrations"):
        run_migrations(conn, orphaning)
    assert "orphans: migration left 1 new rows with dangling references" in caplog.text
    conn.close()
