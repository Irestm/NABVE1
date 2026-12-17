from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest

from core import migrations
from core.migrations import list_backups
from core.sqlite_connection import open_connection
from modules.delayed_execution.domain import DelayedCommand, DelayedCommandStatus
from modules.delayed_execution.repository import MIGRATIONS, DelayedCommandRepository, ensure_schema

_EXPECTED_COLUMNS: list[str] = [
    "id",
    "command_name",
    "command_params",
    "run_at",
    "original_text",
    "pre_confirmed",
    "status",
    "created_at",
]


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(migrations, "DATA_DIR", tmp_path)
    migrations.reset_cache()
    yield
    migrations.reset_cache()


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = open_connection(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def _columns(conn: sqlite3.Connection) -> list[str]:
    return [row[1] for row in conn.execute("PRAGMA table_info(delayed_commands)")]


def _create_legacy(db_path: Path) -> None:
    legacy = sqlite3.connect(db_path)
    legacy.execute(
        """
        CREATE TABLE delayed_commands (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            command_name TEXT NOT NULL,
            command_params TEXT NOT NULL,
            run_at TEXT NOT NULL,
            original_text TEXT NOT NULL,
            pre_confirmed INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL
        )
        """
    )
    legacy.executemany(
        "INSERT INTO delayed_commands (command_name, command_params, run_at, original_text, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        [
            ("volume", '{"level": 30}', "2030-01-01T10:00:00", "через час тише", "2029-12-31T09:00:00"),
            ("lock_screen", "{}", "2030-01-01T11:00:00", "через два часа заблокируй", "2029-12-31T09:00:00"),
        ],
    )
    legacy.commit()
    legacy.close()


def test_fresh_database_gets_full_schema_and_version(tmp_path: Path) -> None:
    conn = _connect(tmp_path / "assistant.db")
    ensure_schema(conn)
    assert _columns(conn) == _EXPECTED_COLUMNS
    assert migrations.current_version(conn, MIGRATIONS) == 1
    assert list_backups("assistant") == []
    conn.close()


def test_legacy_table_keeps_rows_and_is_backed_up(tmp_path: Path) -> None:
    db_path = tmp_path / "assistant.db"
    _create_legacy(db_path)
    conn = _connect(db_path)
    ensure_schema(conn)
    rows = conn.execute("SELECT command_name, pre_confirmed, status FROM delayed_commands ORDER BY id").fetchall()
    assert [tuple(row) for row in rows] == [("volume", 0, "pending"), ("lock_screen", 0, "pending")]
    assert _columns(conn) == _EXPECTED_COLUMNS
    assert migrations.current_version(conn, MIGRATIONS) == 1
    assert len(list_backups("assistant")) == 1
    conn.close()


def test_second_run_after_cache_reset_is_idempotent(tmp_path: Path) -> None:
    db_path = tmp_path / "assistant.db"
    _create_legacy(db_path)
    conn = _connect(db_path)
    ensure_schema(conn)
    migrations.reset_cache()
    ensure_schema(conn)
    assert _columns(conn) == _EXPECTED_COLUMNS
    assert conn.execute("SELECT COUNT(*) FROM delayed_commands").fetchone()[0] == 2
    assert migrations.current_version(conn, MIGRATIONS) == 1
    assert len(list_backups("assistant")) == 1
    conn.close()


def test_repository_works_on_migrated_legacy_database(tmp_path: Path) -> None:
    db_path = tmp_path / "assistant.db"
    _create_legacy(db_path)
    conn = _connect(db_path)
    repo = DelayedCommandRepository(conn)
    new_id = repo.add(
        DelayedCommand(
            command_name="suspend",
            command_params={},
            run_at=datetime(2030, 1, 1, 12, 0),
            original_text="через три часа сон",
        )
    )
    stored = repo.get(new_id)
    assert stored is not None and stored.command_name == "suspend"
    assert [command.command_name for command in repo.list_pending()] == ["volume", "lock_screen", "suspend"]
    assert repo.set_status(1, DelayedCommandStatus.DONE) is True
    conn.close()
