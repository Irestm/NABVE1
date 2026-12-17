from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from core import migrations
from core.migrations import list_backups
from modules.messaging.domain import OutboundMessage, PendingMessage, WatchedContact
from modules.messaging.repository import (
    MIGRATIONS,
    OutboundMessageRepository,
    PendingMessageRepository,
    WatchedContactRepository,
    _create_v1,
    ensure_schema,
)

TABLES: set[str] = {
    "messaging_watched_contacts",
    "messaging_pending_messages",
    "messaging_outbound_queue",
}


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


def _legacy_database(path: Path) -> None:
    conn = sqlite3.connect(path)
    _create_v1(conn)
    conn.execute(
        "INSERT INTO messaging_watched_contacts (source, identifier, note, created_at) "
        "VALUES ('telegram', '@alice', 'work', '2026-01-01T10:00:00')"
    )
    conn.execute(
        "INSERT INTO messaging_pending_messages (source, sender_identifier, sender_label, text, received_at) "
        "VALUES ('telegram', '@alice', 'Alice', 'hello', '2026-01-01T11:00:00')"
    )
    conn.commit()
    conn.close()


def test_fresh_database_gets_all_tables_and_version(tmp_path: Path) -> None:
    conn = _connect(tmp_path / "assistant.db")
    ensure_schema(conn)
    assert _tables(conn) >= TABLES
    assert _version(conn) == MIGRATIONS.latest
    assert list_backups() == []
    conn.close()


def test_legacy_database_keeps_rows_and_is_backed_up_once(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _legacy_database(db)
    conn = _connect(db)
    ensure_schema(conn)
    ensure_schema(conn)
    assert tuple(conn.execute("SELECT identifier, note FROM messaging_watched_contacts").fetchone()) == (
        "@alice",
        "work",
    )
    assert tuple(conn.execute("SELECT text, status FROM messaging_pending_messages").fetchone()) == ("hello", "pending")
    assert _version(conn) == MIGRATIONS.latest
    assert len(list_backups("assistant")) == 1
    conn.close()


def test_second_run_after_cache_reset_is_idempotent(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _legacy_database(db)
    conn = _connect(db)
    ensure_schema(conn)
    migrations.reset_cache()
    ensure_schema(conn)
    assert _version(conn) == MIGRATIONS.latest
    assert conn.execute("SELECT COUNT(*) FROM messaging_watched_contacts").fetchone()[0] == 1
    assert len(list_backups("assistant")) == 1
    conn.close()


def test_repositories_work_on_migrated_legacy_database(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _legacy_database(db)
    conn = _connect(db)
    contacts = WatchedContactRepository(conn)
    messages = PendingMessageRepository(conn)
    outbound = OutboundMessageRepository(conn)
    contacts.add(WatchedContact(source="telegram", identifier="@bob"))
    messages.add(PendingMessage(source="telegram", sender_identifier="@bob", sender_label="Bob", text="hi"))
    outbound.add(OutboundMessage(source="telegram", recipient_identifier="@alice", text="ok"))
    conn.commit()
    assert sorted(contact.identifier for contact in contacts.list_all()) == ["@alice", "@bob"]
    existing = contacts.find("telegram", "@alice")
    assert existing is not None and existing.note == "work"
    assert [message.text for message in messages.list_pending()] == ["hello", "hi"]
    assert [item.text for item in outbound.list_pending()] == ["ok"]
    conn.close()
