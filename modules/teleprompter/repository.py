from __future__ import annotations

import sqlite3

from core.ports import AbstractRepository
from core.sqlite_connection import inserted_id
from modules.teleprompter.domain import Script, ScriptSummary


class ScriptRepository(AbstractRepository[Script, int]):
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, item: Script) -> int:
        cursor = self._conn.execute(
            "INSERT INTO teleprompter_scripts (title, content, updated_at) VALUES (?, ?, ?)",
            (item.title, item.content, item.updated_at),
        )
        return inserted_id(cursor)

    def get(self, key: int) -> Script | None:
        row = self._conn.execute(
            "SELECT id, title, content, updated_at FROM teleprompter_scripts WHERE id = ?", (key,)
        ).fetchone()
        return Script(**dict(row)) if row else None

    def update(self, item: Script) -> bool:
        cursor = self._conn.execute(
            "UPDATE teleprompter_scripts SET title = ?, content = ?, updated_at = ? WHERE id = ?",
            (item.title, item.content, item.updated_at, item.id),
        )
        return cursor.rowcount > 0

    def delete(self, key: int) -> bool:
        return self._conn.execute("DELETE FROM teleprompter_scripts WHERE id = ?", (key,)).rowcount > 0

    def list_all(self) -> list[ScriptSummary]:
        rows = self._conn.execute(
            "SELECT id, title, updated_at FROM teleprompter_scripts ORDER BY updated_at DESC, id DESC"
        ).fetchall()
        return [ScriptSummary(**dict(row)) for row in rows]


class SettingsRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def load(self) -> str | None:
        row = self._conn.execute("SELECT value FROM teleprompter_settings WHERE id = 1").fetchone()
        return str(row["value"]) if row else None

    def save(self, value: str) -> None:
        self._conn.execute(
            "INSERT INTO teleprompter_settings (id, value) VALUES (1, ?) "
            "ON CONFLICT(id) DO UPDATE SET value = excluded.value",
            (value,),
        )
