from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest

from core import migrations
from core.migrations import list_backups
from core.sqlite_connection import open_connection
from modules.calendar.domain import CalendarEvent, RecurrenceRule
from modules.calendar.repository import MIGRATIONS, CalendarEventRepository, ensure_schema

_EXPECTED_COLUMNS: list[str] = [
    "id",
    "title",
    "event_time",
    "remind_before_minutes",
    "notified",
    "created_at",
    "color",
    "category",
    "recurrence",
    "critical",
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
    return [row[1] for row in conn.execute("PRAGMA table_info(calendar_events)")]


def _create_legacy(db_path: Path) -> None:
    legacy = sqlite3.connect(db_path)
    legacy.execute(
        """
        CREATE TABLE calendar_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            event_time TEXT NOT NULL,
            remind_before_minutes INTEGER NOT NULL DEFAULT 0,
            notified INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """
    )
    legacy.executemany(
        "INSERT INTO calendar_events (title, event_time, remind_before_minutes, notified, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        [
            ("Dentist", "2030-01-01T10:00:00", 15, 0, "2029-12-01T09:00:00"),
            ("Call", "2030-01-02T11:00:00", 0, 1, "2029-12-02T09:00:00"),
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


def test_legacy_table_keeps_rows_gains_columns_and_is_backed_up(tmp_path: Path) -> None:
    db_path = tmp_path / "assistant.db"
    _create_legacy(db_path)
    conn = _connect(db_path)
    ensure_schema(conn)
    rows = conn.execute(
        "SELECT title, remind_before_minutes, notified, color, category, recurrence, critical "
        "FROM calendar_events ORDER BY id"
    ).fetchall()
    assert [tuple(row) for row in rows] == [
        ("Dentist", 15, 0, None, None, RecurrenceRule.NONE.value, 0),
        ("Call", 0, 1, None, None, RecurrenceRule.NONE.value, 0),
    ]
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
    assert conn.execute("SELECT COUNT(*) FROM calendar_events").fetchone()[0] == 2
    assert migrations.current_version(conn, MIGRATIONS) == 1
    assert len(list_backups("assistant")) == 1
    conn.close()


def test_repository_works_on_migrated_legacy_database(tmp_path: Path) -> None:
    db_path = tmp_path / "assistant.db"
    _create_legacy(db_path)
    conn = _connect(db_path)
    repo = CalendarEventRepository(conn)
    new_id = repo.add(CalendarEvent(title="Review", event_time=datetime(2030, 2, 1, 9, 0), critical=True))
    stored = repo.get(new_id)
    legacy = repo.get(1)
    assert stored is not None and stored.title == "Review" and stored.critical is True
    assert legacy is not None and legacy.title == "Dentist" and legacy.recurrence is RecurrenceRule.NONE
    conn.close()
