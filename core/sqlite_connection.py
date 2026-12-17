from __future__ import annotations

import sqlite3
from pathlib import Path

BUSY_TIMEOUT_SECONDS: float = 10.0


def open_connection(db_path: Path | str) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path, timeout=BUSY_TIMEOUT_SECONDS)
    connection.execute(f"PRAGMA busy_timeout = {int(BUSY_TIMEOUT_SECONDS * 1000)}")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def inserted_id(cursor: sqlite3.Cursor) -> int:
    row_id: int | None = cursor.lastrowid
    if row_id is None:
        raise RuntimeError("SQLite INSERT did not return lastrowid")
    return row_id
