from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from core import migrations
from core.migrations import list_backups
from modules.meeting_recorder.domain import Recording, RecordingStatus, TranscriptStatus
from modules.meeting_recorder.repository import (
    MIGRATIONS,
    MeetingRecordingRepository,
    _create_v1,
    ensure_schema,
)


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(migrations, "DATA_DIR", tmp_path)
    migrations.reset_cache()
    yield
    migrations.reset_cache()


def _connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def _tables(conn: sqlite3.Connection) -> set[str]:
    return {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def _version(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT version FROM schema_migrations WHERE component = ?", (MIGRATIONS.component,)).fetchone()
    return int(row[0])


def _legacy_database(path: Path) -> None:
    conn = sqlite3.connect(path)
    _create_v1(conn)
    conn.execute(
        "INSERT INTO meeting_recordings (dir_path, created_at, status, size_bytes, context_label) "
        "VALUES ('/rec/1', '2026-01-01T10:00:00', 'ready', 1024, 'standup')"
    )
    conn.execute(
        "INSERT INTO meeting_recordings (dir_path, created_at, status, transcript_status) "
        "VALUES ('/rec/2', '2026-01-02T10:00:00', 'ready', 'done')"
    )
    conn.commit()
    conn.close()


def test_fresh_database_gets_table_and_version(tmp_path: Path) -> None:
    conn = _connect(tmp_path / "assistant.db")
    ensure_schema(conn)
    assert "meeting_recordings" in _tables(conn)
    assert _version(conn) == MIGRATIONS.latest
    assert list_backups() == []
    conn.close()


def test_legacy_database_keeps_rows_and_is_backed_up_once(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _legacy_database(db)
    conn = _connect(db)
    ensure_schema(conn)
    ensure_schema(conn)
    rows = conn.execute("SELECT dir_path, size_bytes, context_label FROM meeting_recordings ORDER BY id").fetchall()
    assert [tuple(row) for row in rows] == [("/rec/1", 1024, "standup"), ("/rec/2", 0, None)]
    assert _version(conn) == MIGRATIONS.latest
    assert len(list_backups("assistant")) == 1
    conn.close()


def test_second_run_after_cache_reset_is_idempotent(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _legacy_database(db)
    conn = _connect(db)
    ensure_schema(conn)
    migrations.reset_cache()
    ensure_schema(conn)
    assert _version(conn) == MIGRATIONS.latest
    assert conn.execute("SELECT COUNT(*) FROM meeting_recordings").fetchone()[0] == 2
    assert len(list_backups("assistant")) == 1
    conn.close()


def test_repository_works_on_migrated_legacy_database(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _legacy_database(db)
    conn = _connect(db)
    repo = MeetingRecordingRepository(conn)
    new_id = repo.add(Recording(dir_path="/rec/3", status=RecordingStatus.READY))
    conn.commit()
    pending = repo.list_ready_pending_transcript()
    assert [recording.dir_path for recording in pending] == ["/rec/1", "/rec/3"]
    assert pending[0].transcript_status is TranscriptStatus.PENDING
    stored = repo.get(new_id)
    assert stored is not None and stored.dir_path == "/rec/3"
    assert len(repo.list_all()) == 3
    conn.close()
