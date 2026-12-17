from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from core import migrations
from core.migrations import list_backups
from core.sqlite_connection import open_connection
from modules.gmail.repository import MIGRATIONS, GmailSyncRepository, ensure_schema

_EXPECTED_COLUMNS: list[str] = ["id", "last_history_id", "processed_message_ids"]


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
    return [row[1] for row in conn.execute("PRAGMA table_info(gmail_sync_state)")]


def _create_legacy(db_path: Path) -> None:
    legacy = sqlite3.connect(db_path)
    legacy.execute("CREATE TABLE gmail_sync_state (id INTEGER PRIMARY KEY CHECK (id = 1), last_history_id TEXT)")
    legacy.execute("INSERT INTO gmail_sync_state (id, last_history_id) VALUES (1, '12345')")
    legacy.execute("CREATE TABLE unrelated (id INTEGER PRIMARY KEY, note TEXT)")
    legacy.execute("INSERT INTO unrelated (note) VALUES ('kept')")
    legacy.commit()
    legacy.close()


def test_fresh_database_gets_full_schema_and_version(tmp_path: Path) -> None:
    conn = _connect(tmp_path / "assistant.db")
    ensure_schema(conn)
    assert _columns(conn) == _EXPECTED_COLUMNS
    assert migrations.current_version(conn, MIGRATIONS) == 1
    assert list_backups("assistant") == []
    conn.close()


def test_legacy_table_keeps_rows_gains_columns_and_is_backed_up(tmp_path: Path) -> None:
    db_path = tmp_path / "assistant.db"
    _create_legacy(db_path)
    conn = _connect(db_path)
    ensure_schema(conn)
    row = conn.execute("SELECT id, last_history_id, processed_message_ids FROM gmail_sync_state").fetchone()
    assert tuple(row) == (1, "12345", None)
    assert conn.execute("SELECT note FROM unrelated").fetchone()[0] == "kept"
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
    assert conn.execute("SELECT COUNT(*) FROM gmail_sync_state").fetchone()[0] == 1
    assert migrations.current_version(conn, MIGRATIONS) == 1
    assert len(list_backups("assistant")) == 1
    conn.close()


def test_repository_works_on_migrated_legacy_database(tmp_path: Path) -> None:
    db_path = tmp_path / "assistant.db"
    _create_legacy(db_path)
    conn = _connect(db_path)
    repo = GmailSyncRepository(conn)
    assert repo.get_last_history_id() == "12345"
    repo.add_processed_message_id("msg-1")
    assert repo.get_processed_message_ids() == {"msg-1"}
    conn.close()
