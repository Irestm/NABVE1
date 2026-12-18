from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core import migrations
from core.config import settings
from core.lifecycle import shutdown
from core.main import app
from core.sqlite_connection import open_connection
from modules.database_backups import http_api, service

client = TestClient(app, headers={"X-Assistant-Token": settings.api_token})


@pytest.fixture(autouse=True)
def _data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(migrations, "DATA_DIR", tmp_path)
    monkeypatch.setattr(service, "DATA_DIR", tmp_path)


def _write(path: Path, body: str) -> None:
    connection = open_connection(path)
    connection.execute("CREATE TABLE IF NOT EXISTS notes (body TEXT)")
    connection.execute("DELETE FROM notes")
    connection.execute("INSERT INTO notes VALUES (?)", (body,))
    connection.commit()
    connection.close()


def _read(path: Path) -> str:
    connection = sqlite3.connect(path)
    body = str(connection.execute("SELECT body FROM notes").fetchone()[0])
    connection.close()
    return body


def _kinds() -> list[str]:
    return sorted(backup.kind for backup in service.restorable_backups())


def test_restore_happens_at_the_next_start_and_can_be_undone(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _write(db, "old")
    (name,) = service.create_manual_backups()
    _write(db, "new")

    restore_id = service.request_restore(name)
    assert _read(db) == "new"
    service.apply_pending_restore()
    assert _read(db) == "old"
    result = service.last_restore()
    assert result is not None and result.restore_id == restore_id and result.error is None
    assert _kinds() == ["before_restore", "manual"]

    undo = next(backup for backup in service.restorable_backups() if backup.kind == "before_restore")
    service.request_restore(undo.path.name)
    service.apply_pending_restore()
    assert _read(db) == "new"


def test_restore_is_attempted_only_once(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _write(db, "old")
    (name,) = service.create_manual_backups()
    service.request_restore(name)
    (tmp_path / "backups" / name).unlink()
    service.apply_pending_restore()
    result = service.last_restore()
    assert result is not None and result.error == "Такой резервной копии нет."
    _write(db, "later")
    service.apply_pending_restore()
    assert _read(db) == "later"


def test_damaged_database_is_set_aside_and_replaced(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _write(db, "old")
    (name,) = service.create_manual_backups()
    db.write_bytes(b"not a database at all" * 100)
    service.request_restore(name)
    service.apply_pending_restore()
    assert _read(db) == "old"
    assert [path.name for path in (tmp_path / "backups").glob("*.damaged")]


def test_damaged_backup_is_refused_and_the_database_is_untouched(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _write(db, "current")
    (name,) = service.create_manual_backups()
    (tmp_path / "backups" / name).write_bytes(b"garbage" * 100)
    response = client.post("/api/backups/restore", json={"name": name})
    assert response.status_code == 422
    service.apply_pending_restore()
    assert _read(db) == "current"


def test_each_kind_keeps_its_own_newest_copies(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _write(db, "x")
    (manual,) = service.create_manual_backups()
    os.utime(tmp_path / "backups" / manual, (1, 1))
    for _ in range(migrations.BACKUP_KEEP + 2):
        migrations.create_backup(db, "before_restore")
        migrations.rotate_backups("assistant")
    assert _kinds() == ["before_restore"] * migrations.BACKUP_KEEP + ["manual"]


def test_oldest_copy_survives_until_it_is_restored(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _write(db, "oldest")
    oldest = migrations.create_backup(db, "before_restore")
    os.utime(oldest, (1, 1))
    _write(db, "newer")
    for _ in range(migrations.BACKUP_KEEP - 1):
        migrations.create_backup(db, "before_restore")
    service.request_restore(oldest.name)
    service.apply_pending_restore()
    assert _read(db) == "oldest"


def test_databases_in_subfolders_are_matched_to_their_backups(tmp_path: Path) -> None:
    nested = tmp_path / "ai_bridge"
    nested.mkdir()
    _write(nested / "state.db", "old")
    copy = migrations.create_backup(nested / "state.db", "manual")
    _write(nested / "state.db", "new")
    service.request_restore(copy.name)
    service.apply_pending_restore()
    assert _read(nested / "state.db") == "old"


def test_api_lists_creates_and_restores(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write(tmp_path / "assistant.db", "x")
    assert client.get("/api/backups").json() == {"backups": [], "last_restore": None}
    (backup,) = client.post("/api/backups").json()["backups"]
    assert backup["database"] == "assistant" and backup["kind"] == "manual"

    for name in ("../assistant.db", "missing.db"):
        assert client.post("/api/backups/restore", json={"name": name}).status_code == 404

    restarts: list[bool] = []
    monkeypatch.setattr(http_api, "RESTART_DELAY_SECONDS", 0)
    monkeypatch.setattr(http_api, "request_process_restart", lambda: restarts.append(True))
    accepted = client.post("/api/backups/restore", json={"name": backup["name"]}).json()
    assert accepted["restarting"] is False and restarts == []
    pending = json.loads((tmp_path / "backups" / "pending_restore.json").read_text())
    assert pending == {"restore_id": accepted["restore_id"], "backup": backup["name"]}


def test_restart_stops_only_this_process_and_only_under_the_watchdog(monkeypatch: pytest.MonkeyPatch) -> None:
    stopped: list[bool] = []
    monkeypatch.setattr(shutdown, "terminate_self", lambda: stopped.append(True))
    monkeypatch.delenv(shutdown.SUPERVISED_ENV, raising=False)
    assert shutdown.request_process_restart() is False and stopped == []
    monkeypatch.setenv(shutdown.SUPERVISED_ENV, "1")
    assert shutdown.request_process_restart() is True and stopped == [True]


def _replace_backup(path: Path, statements: list[str]) -> None:
    path.unlink()
    connection = sqlite3.connect(path)
    for statement in statements:
        connection.execute(statement)
    connection.commit()
    connection.close()


def test_empty_backup_is_refused_and_the_database_is_untouched(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _write(db, "current")
    (name,) = service.create_manual_backups()
    _replace_backup(
        tmp_path / "backups" / name,
        [f"CREATE TABLE {migrations.VERSION_TABLE} (component TEXT PRIMARY KEY, version INTEGER NOT NULL)"],
    )
    response = client.post("/api/backups/restore", json={"name": name})
    assert response.status_code == 422
    assert response.json()["detail"] == "Резервная копия пустая."
    service.apply_pending_restore()
    assert _read(db) == "current"


def test_backup_of_another_database_is_refused(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _write(db, "current")
    (name,) = service.create_manual_backups()
    _replace_backup(tmp_path / "backups" / name, ["CREATE TABLE episodes (title TEXT)"])
    with pytest.raises(service.BackupMismatchError, match="другой базы"):
        service.request_restore(name)
    assert _read(db) == "current"


def test_mismatch_found_only_at_start_leaves_the_database_untouched(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _write(db, "current")
    (name,) = service.create_manual_backups()
    service.request_restore(name)
    _replace_backup(tmp_path / "backups" / name, ["CREATE TABLE episodes (title TEXT)"])
    service.apply_pending_restore()
    result = service.last_restore()
    assert result is not None and result.error == "Резервная копия от другой базы данных."
    assert _read(db) == "current"


def test_damaged_database_at_start_is_replaced_by_the_newest_sound_copy(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _write(db, "saved")
    (name,) = service.create_manual_backups()
    db.write_bytes(b"not a database at all" * 100)

    assert service.recover_damaged_databases() == [name]

    assert _read(db) == "saved"
    assert [path.name for path in (tmp_path / "backups").glob("*.damaged")]


def test_damaged_database_without_backups_is_set_aside_so_the_module_starts_empty(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    db.write_bytes(b"not a database at all" * 100)

    assert service.recover_damaged_databases() == []

    assert not db.exists()
    assert [path.name for path in (tmp_path / "backups").glob("*.damaged")]


def test_healthy_databases_are_left_alone(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _write(db, "fine")

    assert service.recover_damaged_databases() == []

    assert _read(db) == "fine"


def test_locked_database_at_start_is_not_mistaken_for_a_damaged_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db = tmp_path / "assistant.db"
    _write(db, "old")
    service.create_manual_backups()
    _write(db, "new")
    real_connect = sqlite3.connect
    monkeypatch.setattr(
        service.sqlite3, "connect", lambda *args, **kwargs: real_connect(*args, **{**kwargs, "timeout": 0})
    )
    holder = real_connect(db, isolation_level=None)
    holder.execute("PRAGMA journal_mode=DELETE")
    holder.execute("BEGIN EXCLUSIVE")
    try:
        assert service.recover_damaged_databases() == []
    finally:
        holder.execute("ROLLBACK")
        holder.close()

    assert _read(db) == "new"
    assert not list((tmp_path / "backups").glob("*.damaged"))
