from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from core import migrations
from core.migrations import list_backups
from modules.ai_bridge.state_store import MIGRATIONS, StateStore


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(migrations, "DATA_DIR", tmp_path)
    migrations.reset_cache()
    yield
    migrations.reset_cache()


def _version(db: Path) -> int:
    conn = sqlite3.connect(db)
    try:
        row = conn.execute(
            "SELECT version FROM schema_migrations WHERE component = ?", (MIGRATIONS.component,)
        ).fetchone()
        return int(row[0])
    finally:
        conn.close()


def _legacy_database(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    conn.execute("INSERT INTO state (key, value) VALUES ('active_provider', 'gemini'), ('last_reset', '2026-01-01')")
    conn.commit()
    conn.close()


def test_fresh_database_gets_table_and_version(tmp_path: Path) -> None:
    db = tmp_path / "ai_bridge" / "state.db"
    store = StateStore(db)
    assert store.get("missing") is None
    assert _version(db) == MIGRATIONS.latest
    assert list_backups() == []


def test_legacy_database_keeps_rows_and_is_backed_up_once(tmp_path: Path) -> None:
    db = tmp_path / "ai_bridge" / "state.db"
    _legacy_database(db)
    StateStore(db)
    store = StateStore(db)
    assert store.get("active_provider") == "gemini"
    assert store.get("last_reset") == "2026-01-01"
    assert _version(db) == MIGRATIONS.latest
    assert len(list_backups("ai_bridge_state")) == 1


def test_second_run_after_cache_reset_is_idempotent(tmp_path: Path) -> None:
    db = tmp_path / "ai_bridge" / "state.db"
    _legacy_database(db)
    StateStore(db)
    migrations.reset_cache()
    store = StateStore(db)
    assert store.get("active_provider") == "gemini"
    assert _version(db) == MIGRATIONS.latest
    assert len(list_backups("ai_bridge_state")) == 1


def test_store_works_on_migrated_legacy_database(tmp_path: Path) -> None:
    db = tmp_path / "ai_bridge" / "state.db"
    _legacy_database(db)
    store = StateStore(db)
    store.set("active_provider", "chatgpt")
    store.set("new_key", "value")
    assert store.get("active_provider") == "chatgpt"
    assert store.get("new_key") == "value"
    assert store.get("last_reset") == "2026-01-01"
