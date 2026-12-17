from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from core import migrations
from core.migrations import list_backups
from core.sqlite_connection import open_connection
from modules.custom_commands.domain import ActionType, CustomCommand
from modules.custom_commands.repository import MIGRATIONS, CustomCommandRepository, ensure_schema

_EXPECTED_COLUMNS: list[str] = ["id", "trigger_phrase", "action_type", "action_payload", "created_at"]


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
    return [row[1] for row in conn.execute("PRAGMA table_info(custom_commands)")]


def _create_legacy(db_path: Path) -> None:
    legacy = sqlite3.connect(db_path)
    legacy.execute(
        """
        CREATE TABLE custom_commands (
            id TEXT PRIMARY KEY,
            trigger_phrase TEXT NOT NULL,
            action_type TEXT NOT NULL,
            action_payload TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    legacy.executemany(
        "INSERT INTO custom_commands (id, trigger_phrase, action_type, action_payload, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        [
            ("c1", "открой почту", "open_link", '{"url": "https://mail.example"}', "2029-01-01T10:00:00"),
            ("c2", "музыка", "play_audio", '{"path": "/tmp/a.mp3"}', "2029-01-02T10:00:00"),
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
    rows = conn.execute("SELECT id, trigger_phrase, action_type FROM custom_commands ORDER BY id").fetchall()
    assert [tuple(row) for row in rows] == [("c1", "открой почту", "open_link"), ("c2", "музыка", "play_audio")]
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
    assert conn.execute("SELECT COUNT(*) FROM custom_commands").fetchone()[0] == 2
    assert migrations.current_version(conn, MIGRATIONS) == 1
    assert len(list_backups("assistant")) == 1
    conn.close()


def test_repository_works_on_migrated_legacy_database(tmp_path: Path) -> None:
    db_path = tmp_path / "assistant.db"
    _create_legacy(db_path)
    conn = _connect(db_path)
    repo = CustomCommandRepository(conn)
    repo.add(
        CustomCommand(
            id="c3", trigger_phrase="заметки", action_type=ActionType.LAUNCH_APP, action_payload={"app": "notes"}
        )
    )
    stored = repo.get("c3")
    legacy = repo.get("c1")
    assert stored is not None and stored.action_payload == {"app": "notes"}
    assert legacy is not None and legacy.action_type is ActionType.OPEN_LINK
    assert sorted(command.id for command in repo.list_all()) == ["c1", "c2", "c3"]
    conn.close()
