from __future__ import annotations

import sqlite3
from datetime import datetime

from core.logger import get_logger
from core.migrations import Migration, MigrationSet, run_migrations
from core.ports import AbstractRepository
from core.sqlite_connection import inserted_id
from modules.calendar.domain import CalendarEvent, RecurrenceRule

logger = get_logger(__name__)

_TABLE = "calendar_events"


def _create_v1(conn: sqlite3.Connection) -> None:
    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {_TABLE} (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            event_time TEXT NOT NULL,
            remind_before_minutes INTEGER NOT NULL DEFAULT 0,
            notified INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """
    )
    existing_columns = {row[1] for row in conn.execute(f"PRAGMA table_info({_TABLE})")}
    migrations = {
        "color": f"ALTER TABLE {_TABLE} ADD COLUMN color TEXT",
        "category": f"ALTER TABLE {_TABLE} ADD COLUMN category TEXT",
        "recurrence": f"ALTER TABLE {_TABLE} ADD COLUMN recurrence TEXT NOT NULL DEFAULT '{RecurrenceRule.NONE.value}'",
        "critical": f"ALTER TABLE {_TABLE} ADD COLUMN critical INTEGER NOT NULL DEFAULT 0",
    }
    for column, ddl in migrations.items():
        if column not in existing_columns:
            conn.execute(ddl)


MIGRATIONS: MigrationSet = MigrationSet(
    component="calendar",
    migrations=(Migration(1, apply=_create_v1),),
)


def ensure_schema(conn: sqlite3.Connection) -> None:
    run_migrations(conn, MIGRATIONS)


def _row_to_event(row: sqlite3.Row) -> CalendarEvent:
    return CalendarEvent(
        id=row["id"],
        title=row["title"],
        event_time=datetime.fromisoformat(row["event_time"]),
        remind_before_minutes=row["remind_before_minutes"],
        notified=bool(row["notified"]),
        created_at=datetime.fromisoformat(row["created_at"]),
        color=row["color"],
        category=row["category"],
        recurrence=RecurrenceRule(row["recurrence"]),
        critical=bool(row["critical"]),
    )


class CalendarEventRepository(AbstractRepository[CalendarEvent, int]):
    def __init__(self, connection: sqlite3.Connection) -> None:
        ensure_schema(connection)
        self._conn = connection

    def add(self, item: CalendarEvent) -> int:
        created_at = item.created_at or datetime.now()
        cursor = self._conn.execute(
            f"""
            INSERT INTO {_TABLE}
                (title, event_time, remind_before_minutes, notified, created_at, color, category, recurrence, critical)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item.title,
                item.event_time.isoformat(),
                item.remind_before_minutes,
                int(item.notified),
                created_at.isoformat(),
                item.color,
                item.category,
                item.recurrence.value,
                int(item.critical),
            ),
        )
        return inserted_id(cursor)

    def get(self, key: int) -> CalendarEvent | None:
        row = self._conn.execute(f"SELECT * FROM {_TABLE} WHERE id = ?", (key,)).fetchone()
        return _row_to_event(row) if row is not None else None

    def list_upcoming(self, now: datetime, limit: int = 20) -> list[CalendarEvent]:
        rows = self._conn.execute(
            f"""
            SELECT * FROM {_TABLE}
            WHERE event_time >= ? OR recurrence != ?
            """,
            (now.isoformat(), RecurrenceRule.NONE.value),
        ).fetchall()
        events = [_row_to_event(row) for row in rows]
        projected = [(event.next_occurrence_on_or_after(now), event) for event in events]
        projected.sort(key=lambda pair: pair[0])
        return [event for _occurrence, event in projected[:limit]]

    def list_not_notified(self) -> list[CalendarEvent]:
        rows = self._conn.execute(f"SELECT * FROM {_TABLE} WHERE notified = 0").fetchall()
        events: list[CalendarEvent] = []
        for row in rows:
            try:
                events.append(_row_to_event(row))
            except (ValueError, TypeError):
                logger.exception("Skipping unreadable calendar event row %s", row["id"])
        return events

    def delete(self, key: int) -> bool:
        cursor = self._conn.execute(f"DELETE FROM {_TABLE} WHERE id = ?", (key,))
        return cursor.rowcount > 0

    def mark_notified(self, key: int) -> None:
        self._conn.execute(f"UPDATE {_TABLE} SET notified = 1 WHERE id = ?", (key,))

    def reschedule_recurrence(self, key: int, next_event_time: datetime) -> None:
        """Advances a recurring event to its next occurrence in place
        (same row keeps its id/title/color/category — a recurring event is
        one logical thing, not N separate rows) and clears `notified` so
        check_due_reminders fires again for that next occurrence instead of
        the event going silent after its first reminder."""
        self._conn.execute(
            f"UPDATE {_TABLE} SET event_time = ?, notified = 0 WHERE id = ?",
            (next_event_time.isoformat(), key),
        )
