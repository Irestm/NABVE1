from __future__ import annotations

import sqlite3
import time
from pathlib import Path

BUSY_TIMEOUT_SECONDS: float = 10.0
WAL_RETRY_SECONDS: float = 0.01


def _use_wal(connection: sqlite3.Connection) -> None:
    deadline = time.monotonic() + BUSY_TIMEOUT_SECONDS
    while True:
        try:
            connection.execute("PRAGMA journal_mode = WAL")
            return
        except sqlite3.OperationalError as exc:
            if exc.sqlite_errorcode & 0xFF not in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                raise
            if time.monotonic() > deadline:
                raise
            time.sleep(WAL_RETRY_SECONDS)


def open_connection(db_path: Path | str) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path, timeout=BUSY_TIMEOUT_SECONDS)
    connection.execute(f"PRAGMA busy_timeout = {int(BUSY_TIMEOUT_SECONDS * 1000)}")
    _use_wal(connection)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def inserted_id(cursor: sqlite3.Cursor) -> int:
    row_id: int | None = cursor.lastrowid
    if row_id is None:
        raise RuntimeError("SQLite INSERT did not return lastrowid")
    return row_id
