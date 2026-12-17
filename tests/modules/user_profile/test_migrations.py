from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from core import migrations
from core.migrations import list_backups
from core.sqlite_connection import open_connection
from modules.user_profile.domain import FactCategory, ProfileFact
from modules.user_profile.repository import MIGRATIONS, ProfileFactRepository, ensure_schema

_EXPECTED_COLUMNS: list[str] = [
    "key",
    "value_encrypted",
    "updated_at",
    "category",
    "importance",
    "learned_at",
    "last_used_at",
]
_LEGACY_UPDATED_AT: str = datetime(2020, 1, 1, tzinfo=UTC).isoformat()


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
    return [row[1] for row in conn.execute("PRAGMA table_info(user_profile)")]


def _create_legacy(db_path: Path) -> None:
    legacy = sqlite3.connect(db_path)
    legacy.execute(
        "CREATE TABLE user_profile (key TEXT PRIMARY KEY, value_encrypted BLOB NOT NULL, updated_at TEXT NOT NULL)"
    )
    legacy.executemany(
        "INSERT INTO user_profile (key, value_encrypted, updated_at) VALUES (?, ?, ?)",
        [("alpha", b"opaque-1", _LEGACY_UPDATED_AT), ("beta", b"opaque-2", _LEGACY_UPDATED_AT)],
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
        "SELECT key, value_encrypted, category, importance, learned_at, last_used_at FROM user_profile ORDER BY key"
    ).fetchall()
    assert [tuple(row) for row in rows] == [
        ("alpha", b"opaque-1", FactCategory.CORE.value, 1.0, _LEGACY_UPDATED_AT, _LEGACY_UPDATED_AT),
        ("beta", b"opaque-2", FactCategory.CORE.value, 1.0, _LEGACY_UPDATED_AT, _LEGACY_UPDATED_AT),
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
    assert conn.execute("SELECT COUNT(*) FROM user_profile").fetchone()[0] == 2
    assert migrations.current_version(conn, MIGRATIONS) == 1
    assert len(list_backups("assistant")) == 1
    conn.close()


def test_repository_works_on_migrated_legacy_database(tmp_path: Path) -> None:
    db_path = tmp_path / "assistant.db"
    _create_legacy(db_path)
    conn = _connect(db_path)
    repo = ProfileFactRepository(conn)
    now = datetime.now(UTC)
    repo.add(
        ProfileFact(
            key="gamma", value="секрет", category=FactCategory.CORE, importance=1.0, learned_at=now, last_used_at=now
        )
    )
    stored = repo.get("gamma")
    assert stored is not None and stored.value == "секрет"
    assert repo.list_keys() == ["alpha", "beta", "gamma"]
    conn.close()
