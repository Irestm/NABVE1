from __future__ import annotations

import threading
from pathlib import Path

import pytest

from core.sqlite_connection import BUSY_TIMEOUT_SECONDS, inserted_id, open_connection
from modules.ai_bridge.state_store import StateStore


def test_open_connection_enables_wal_and_busy_timeout(tmp_path: Path) -> None:
    connection = open_connection(tmp_path / "db.sqlite")
    try:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert connection.execute("PRAGMA busy_timeout").fetchone()[0] == int(BUSY_TIMEOUT_SECONDS * 1000)
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    finally:
        connection.close()


def test_concurrent_writers_do_not_hit_database_locked(tmp_path: Path) -> None:
    db_path = tmp_path / "concurrent.sqlite"
    setup = open_connection(db_path)
    with setup:
        setup.execute("CREATE TABLE items (worker INTEGER NOT NULL, n INTEGER NOT NULL)")
    setup.close()

    workers = 6
    per_worker = 40
    errors: list[BaseException] = []

    def write(worker: int) -> None:
        try:
            for n in range(per_worker):
                connection = open_connection(db_path)
                try:
                    with connection:
                        connection.execute("INSERT INTO items (worker, n) VALUES (?, ?)", (worker, n))
                finally:
                    connection.close()
        except BaseException as exc:
            errors.append(exc)

    threads = [threading.Thread(target=write, args=(i,)) for i in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert errors == []
    check = open_connection(db_path)
    try:
        assert check.execute("SELECT COUNT(*) FROM items").fetchone()[0] == workers * per_worker
    finally:
        check.close()


def test_state_store_uses_wal(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "state.db")
    store.set("active", "ollama")
    assert store.get("active") == "ollama"
    connection = open_connection(tmp_path / "state.db")
    try:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    finally:
        connection.close()


def test_inserted_id_returns_rowid_and_rejects_missing(tmp_path: Path) -> None:
    connection = open_connection(tmp_path / "db.sqlite")
    try:
        connection.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, v TEXT)")
        assert inserted_id(connection.execute("INSERT INTO t (v) VALUES ('a')")) == 1
        cursor = connection.cursor()
        assert cursor.lastrowid is None
        with pytest.raises(RuntimeError):
            inserted_id(cursor)
    finally:
        connection.close()
