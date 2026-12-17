from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from core import migrations
from core.migrations import list_backups
from core.sqlite_connection import open_connection
from modules.image_generation.domain import GeneratedImage
from modules.image_generation.repository import MIGRATIONS, GeneratedImageRepository, ensure_schema

_EXPECTED_COLUMNS: list[str] = ["id", "dir_path", "prompt", "source", "created_at"]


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
    return [row[1] for row in conn.execute("PRAGMA table_info(generated_images)")]


def _create_legacy(db_path: Path) -> None:
    legacy = sqlite3.connect(db_path)
    legacy.execute(
        """
        CREATE TABLE generated_images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dir_path TEXT NOT NULL,
            prompt TEXT NOT NULL,
            source TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    legacy.executemany(
        "INSERT INTO generated_images (dir_path, prompt, source, created_at) VALUES (?, ?, ?, ?)",
        [
            ("/images/1", "кот в шляпе", "pollinations", "2029-01-01T10:00:00"),
            ("/images/2", "закат над морем", "pollinations", "2029-01-02T10:00:00"),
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
    rows = conn.execute("SELECT dir_path, prompt FROM generated_images ORDER BY id").fetchall()
    assert [tuple(row) for row in rows] == [("/images/1", "кот в шляпе"), ("/images/2", "закат над морем")]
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
    assert conn.execute("SELECT COUNT(*) FROM generated_images").fetchone()[0] == 2
    assert migrations.current_version(conn, MIGRATIONS) == 1
    assert len(list_backups("assistant")) == 1
    conn.close()


def test_repository_works_on_migrated_legacy_database(tmp_path: Path) -> None:
    db_path = tmp_path / "assistant.db"
    _create_legacy(db_path)
    conn = _connect(db_path)
    repo = GeneratedImageRepository(conn)
    new_id = repo.add(GeneratedImage(dir_path="/images/3", prompt="лес", source="pollinations"))
    stored = repo.get(new_id)
    assert stored is not None and stored.prompt == "лес"
    assert len(repo.list_all()) == 3
    conn.close()
