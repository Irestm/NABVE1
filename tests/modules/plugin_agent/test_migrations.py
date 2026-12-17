from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from core import migrations
from core.migrations import list_backups
from modules.plugin_agent.domain import GapCandidate
from modules.plugin_agent.repository import (
    MIGRATIONS,
    GapCandidateRepository,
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


def _legacy_database(path: Path, with_orphans: bool = False) -> None:
    conn = sqlite3.connect(path)
    _create_v1(conn)
    conn.execute(
        "INSERT INTO plugin_gap_candidates (id, representative_text, created_at, last_seen) "
        "VALUES (1, 'включи вентилятор', '2026-01-01T10:00:00', '2026-01-01T10:05:00')"
    )
    conn.execute(
        "INSERT INTO plugin_gap_events (candidate_id, raw_text, created_at) "
        "VALUES (1, 'включи вентилятор', '2026-01-01T10:00:00')"
    )
    if with_orphans:
        conn.execute(
            "INSERT INTO plugin_gap_events (candidate_id, raw_text, created_at) "
            "VALUES (42, 'сирота', '2026-01-01T10:01:00'), (43, 'ещё сирота', '2026-01-01T10:02:00')"
        )
    conn.commit()
    conn.close()


def test_fresh_database_gets_all_tables_and_version(tmp_path: Path) -> None:
    conn = _connect(tmp_path / "assistant.db")
    ensure_schema(conn)
    assert {"plugin_gap_candidates", "plugin_gap_events"} <= _tables(conn)
    assert _version(conn) == MIGRATIONS.latest == 2
    assert list_backups() == []
    conn.close()


def test_legacy_database_keeps_rows_and_is_backed_up_once(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _legacy_database(db)
    conn = _connect(db)
    ensure_schema(conn)
    ensure_schema(conn)
    assert conn.execute("SELECT representative_text FROM plugin_gap_candidates").fetchone()[0] == "включи вентилятор"
    assert conn.execute("SELECT COUNT(*) FROM plugin_gap_events").fetchone()[0] == 1
    assert _version(conn) == MIGRATIONS.latest
    assert len(list_backups("assistant")) == 1
    conn.close()


def test_orphan_events_are_removed_and_foreign_keys_hold(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _legacy_database(db, with_orphans=True)
    conn = _connect(db)
    ensure_schema(conn)
    rows = conn.execute("SELECT candidate_id, raw_text FROM plugin_gap_events").fetchall()
    assert [tuple(row) for row in rows] == [(1, "включи вентилятор")]
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    conn.close()


def test_orphan_cleanup_upgrades_database_already_at_version_one(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _legacy_database(db, with_orphans=True)
    conn = _connect(db)
    conn.execute("CREATE TABLE schema_migrations (component TEXT PRIMARY KEY, version INTEGER NOT NULL)")
    conn.execute("INSERT INTO schema_migrations (component, version) VALUES (?, 1)", (MIGRATIONS.component,))
    conn.commit()
    ensure_schema(conn)
    assert conn.execute("SELECT COUNT(*) FROM plugin_gap_events").fetchone()[0] == 1
    assert _version(conn) == 2
    assert len(list_backups("assistant")) == 1
    conn.close()


def test_second_run_after_cache_reset_is_idempotent(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _legacy_database(db, with_orphans=True)
    conn = _connect(db)
    ensure_schema(conn)
    migrations.reset_cache()
    ensure_schema(conn)
    assert _version(conn) == MIGRATIONS.latest
    assert conn.execute("SELECT COUNT(*) FROM plugin_gap_candidates").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM plugin_gap_events").fetchone()[0] == 1
    assert len(list_backups("assistant")) == 1
    conn.close()


def test_repository_works_on_migrated_legacy_database(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _legacy_database(db, with_orphans=True)
    conn = _connect(db)
    conn.execute("PRAGMA foreign_keys = ON")
    repo = GapCandidateRepository(conn)
    new_id = repo.add(GapCandidate(representative_text="открой калькулятор"))
    now = datetime.now()
    repo.record_event(new_id, "открой калькулятор", now)
    repo.record_event(1, "включи вентилятор", now)
    conn.commit()
    with pytest.raises(sqlite3.IntegrityError):
        repo.record_event(999, "сирота", now)
    cutoff = now - timedelta(minutes=1)
    assert repo.count_recent_events(new_id, cutoff) == 1
    assert repo.count_recent_events(1, cutoff) == 1
    assert {candidate.id for candidate in repo.list_open()} == {1, new_id}
    conn.close()
