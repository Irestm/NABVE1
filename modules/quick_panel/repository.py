from __future__ import annotations

import sqlite3
from collections.abc import Sequence

from modules.quick_panel.domain import Pin


class PinRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def list_all(self) -> list[Pin]:
        rows = self._conn.execute("SELECT id, title, icon FROM quick_panel_pins ORDER BY position").fetchall()
        return [Pin(**dict(row)) for row in rows]

    def replace_all(self, pins: Sequence[Pin]) -> None:
        self._conn.execute("DELETE FROM quick_panel_pins")
        self._conn.executemany(
            "INSERT INTO quick_panel_pins (id, title, icon, position) VALUES (?, ?, ?, ?)",
            [(pin.id, pin.title, pin.icon, position) for position, pin in enumerate(pins)],
        )
