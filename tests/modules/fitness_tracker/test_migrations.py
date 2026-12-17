from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from core import migrations
from core.migrations import list_backups
from modules.fitness_tracker.domain import BioProfileSnapshot, BodyMeasurement
from modules.fitness_tracker.repository import (
    MIGRATIONS,
    BioProfileHistoryRepository,
    BodyMeasurementRepository,
    _create_v1,
    ensure_schema,
)

TABLES: set[str] = {
    "fitness_bio_profile_history",
    "fitness_body_measurements",
    "fitness_goals",
    "fitness_meals_log",
    "fitness_progress_photos",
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
        "INSERT INTO fitness_bio_profile_history (sex, age, height_cm, weight_kg, bmi, updated_at) "
        "VALUES ('male', 30, 180.0, 78.0, 24.1, '2026-01-01T10:00:00')"
    )
    conn.execute(
        "INSERT INTO fitness_body_measurements (body_part, value_cm, recorded_at) "
        "VALUES ('waist', 82.5, '2026-01-02T10:00:00')"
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
    assert conn.execute("SELECT weight_kg FROM fitness_bio_profile_history").fetchall()[0][0] == 78.0
    assert conn.execute("SELECT value_cm FROM fitness_body_measurements").fetchall()[0][0] == 82.5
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
    assert conn.execute("SELECT COUNT(*) FROM fitness_bio_profile_history").fetchone()[0] == 1
    assert len(list_backups("assistant")) == 1
    conn.close()


def test_repositories_work_on_migrated_legacy_database(tmp_path: Path) -> None:
    db = tmp_path / "assistant.db"
    _legacy_database(db)
    conn = _connect(db)
    bio = BioProfileHistoryRepository(conn)
    measurements = BodyMeasurementRepository(conn)
    bio.add(BioProfileSnapshot(sex="male", age=31, height_cm=180.0, weight_kg=76.0, bmi=23.5))
    measurements.add(BodyMeasurement(body_part="waist", value_cm=80.0))
    conn.commit()
    assert [snapshot.weight_kg for snapshot in bio.list_weight_history()] == [78.0, 76.0]
    assert sorted(item.value_cm for item in measurements.list_all("waist")) == [80.0, 82.5]
    conn.close()
