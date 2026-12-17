from __future__ import annotations

import sqlite3
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from core.config import DATA_DIR
from core.logger import get_logger

logger = get_logger(__name__)

VERSION_TABLE: str = "schema_migrations"
BACKUP_KEEP: int = 5
_BACKUP_SUFFIX: str = ".db"

MigrationStep = Callable[[sqlite3.Connection], None]


@dataclass(frozen=True)
class Migration:
    """One schema step of a component. Exactly one of `script` (plain SQL,
    may hold several statements) or `apply` (Python step for conditional
    changes such as ALTER only when a column is missing) is set."""

    version: int
    script: str | None = None
    apply: MigrationStep | None = None

    def __post_init__(self) -> None:
        if (self.script is None) == (self.apply is None):
            raise ValueError(f"Migration {self.version} needs exactly one of script or apply")


@dataclass(frozen=True)
class MigrationSet:
    """The ordered migrations of one component (a module's tables). Several
    components can share one database file; each keeps its own version in
    the schema_migrations table. `legacy_version_table` names an older
    single-column version table to adopt the version from once."""

    component: str
    migrations: tuple[Migration, ...]
    legacy_version_table: str | None = None

    def __post_init__(self) -> None:
        expected = list(range(1, len(self.migrations) + 1))
        actual = [migration.version for migration in self.migrations]
        if actual != expected:
            raise ValueError(f"Migrations of {self.component} must be numbered 1..N in order, got {actual}")

    @property
    def latest(self) -> int:
        return len(self.migrations)


@dataclass(frozen=True)
class BackupInfo:
    path: Path
    database: str
    created_at: datetime
    size_bytes: int


_lock = threading.RLock()
_backed_up: set[str] = set()


def backup_dir() -> Path:
    return DATA_DIR / "backups"


def database_path(conn: sqlite3.Connection) -> Path | None:
    for row in conn.execute("PRAGMA database_list").fetchall():
        if row[1] == "main":
            return Path(row[2]) if row[2] else None
    return None


def current_version(conn: sqlite3.Connection, migration_set: MigrationSet) -> int:
    _ensure_version_table(conn)
    row = conn.execute(
        f"SELECT version FROM {VERSION_TABLE} WHERE component = ?", (migration_set.component,)
    ).fetchone()
    if row is not None:
        return int(row[0])
    return _legacy_version(conn, migration_set)


def run_migrations(conn: sqlite3.Connection, migration_set: MigrationSet) -> int:
    """Brings the component's tables on this connection's database up to
    the latest version. An up-to-date database costs one SELECT; before the
    first pending step on a database that already holds tables, the file is
    backed up to data/backups once per process (newest BACKUP_KEEP kept)."""
    if _stored_version(conn, migration_set.component) >= migration_set.latest:
        return migration_set.latest
    with _lock:
        return _migrate(conn, migration_set, database_path(conn))


def list_backups(database: str | None = None, directory: Path | None = None) -> list[BackupInfo]:
    root = directory or backup_dir()
    if not root.is_dir():
        return []
    backups: list[BackupInfo] = []
    for item in root.glob(f"*{_BACKUP_SUFFIX}"):
        name = _backup_database_name(item)
        if name is None or (database is not None and name != database):
            continue
        stat = item.stat()
        backups.append(
            BackupInfo(
                path=item,
                database=name,
                created_at=datetime.fromtimestamp(stat.st_mtime),
                size_bytes=stat.st_size,
            )
        )
    backups.sort(key=lambda backup: (backup.created_at, backup.path.name), reverse=True)
    return backups


def restore_backup(backup_path: Path, db_path: Path) -> None:
    """Overwrites db_path with the backup's contents through the sqlite
    backup API (safe with WAL). Callers should restart the backend
    afterwards so no open connection keeps the old pages cached."""
    if not backup_path.is_file():
        raise FileNotFoundError(backup_path)
    with _lock:
        source = sqlite3.connect(backup_path)
        target = sqlite3.connect(db_path)
        try:
            source.backup(target)
        finally:
            target.close()
            source.close()
        logger.info("Restored %s from backup %s", db_path, backup_path.name)


def reset_cache() -> None:
    with _lock:
        _backed_up.clear()


def _stored_version(conn: sqlite3.Connection, component: str) -> int:
    try:
        row = conn.execute(f"SELECT version FROM {VERSION_TABLE} WHERE component = ?", (component,)).fetchone()
    except sqlite3.OperationalError:
        return 0
    return int(row[0]) if row is not None else 0


def _migrate(conn: sqlite3.Connection, migration_set: MigrationSet, path: Path | None) -> int:
    version = current_version(conn, migration_set)
    if version >= migration_set.latest:
        _store_version(conn, migration_set.component, version)
        return version
    if path is not None:
        _backup_once(conn, path, migration_set.component, version)
    isolation_level = conn.isolation_level
    foreign_keys = bool(conn.execute("PRAGMA foreign_keys").fetchone()[0])
    if conn.in_transaction:
        conn.commit()
    dangling_before = len(conn.execute("PRAGMA foreign_key_check").fetchall())
    conn.isolation_level = None
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        for migration in migration_set.migrations[version:]:
            _apply(conn, migration_set.component, migration)
            logger.info("Migrated %s to version %d", migration_set.component, migration.version)
        dangling_after = len(conn.execute("PRAGMA foreign_key_check").fetchall())
        if dangling_after > dangling_before:
            logger.warning(
                "%s: migration left %d new rows with dangling references",
                migration_set.component,
                dangling_after - dangling_before,
            )
    finally:
        conn.execute(f"PRAGMA foreign_keys = {'ON' if foreign_keys else 'OFF'}")
        conn.isolation_level = isolation_level
    return migration_set.latest


def _apply(conn: sqlite3.Connection, component: str, migration: Migration) -> None:
    conn.execute("BEGIN")
    try:
        if migration.script is not None:
            for statement in _split_statements(migration.script):
                conn.execute(statement)
        elif migration.apply is not None:
            migration.apply(conn)
        conn.execute(
            f"INSERT INTO {VERSION_TABLE} (component, version) VALUES (?, ?) "
            "ON CONFLICT(component) DO UPDATE SET version = excluded.version",
            (component, migration.version),
        )
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def _split_statements(script: str) -> list[str]:
    statements: list[str] = []
    buffer = ""
    for line in script.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            if buffer.strip():
                statements.append(buffer.strip())
            buffer = ""
    if buffer.strip():
        raise ValueError(f"Incomplete SQL statement in migration: {buffer.strip()[:80]}")
    return statements


def _ensure_version_table(conn: sqlite3.Connection) -> None:
    conn.execute(f"CREATE TABLE IF NOT EXISTS {VERSION_TABLE} (component TEXT PRIMARY KEY, version INTEGER NOT NULL)")
    if conn.in_transaction:
        conn.commit()


def _legacy_version(conn: sqlite3.Connection, migration_set: MigrationSet) -> int:
    table = migration_set.legacy_version_table
    if table is None or not _table_exists(conn, table):
        return 0
    row = conn.execute(f"SELECT MAX(version) FROM {table}").fetchone()
    return int(row[0]) if row is not None and row[0] is not None else 0


def _store_version(conn: sqlite3.Connection, component: str, version: int) -> None:
    exists = conn.execute(f"SELECT 1 FROM {VERSION_TABLE} WHERE component = ?", (component,)).fetchone()
    if exists is None and version > 0:
        conn.execute(f"INSERT INTO {VERSION_TABLE} (component, version) VALUES (?, ?)", (component, version))
        conn.commit()


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    row = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)).fetchone()
    return row is not None


def _has_user_tables(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' AND name != ?",
        (VERSION_TABLE,),
    ).fetchone()
    return row is not None


def _backup_once(conn: sqlite3.Connection, path: Path, component: str, version: int) -> None:
    resolved = str(path.resolve())
    if resolved in _backed_up or not _has_user_tables(conn):
        return
    directory = backup_dir()
    directory.mkdir(parents=True, exist_ok=True)
    name = _database_name(path)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target_path = directory / f"{name}--{stamp}--{component}-v{version}{_BACKUP_SUFFIX}"
    if conn.in_transaction:
        conn.commit()
    target = sqlite3.connect(target_path)
    try:
        conn.backup(target)
    finally:
        target.close()
    _backed_up.add(resolved)
    logger.info("Backed up %s to %s before migrating %s", path.name, target_path.name, component)
    _rotate(directory, name)


def _rotate(directory: Path, name: str) -> None:
    for stale in list_backups(name, directory)[BACKUP_KEEP:]:
        try:
            stale.path.unlink()
        except OSError:
            logger.exception("Could not remove old backup %s", stale.path)


def _database_name(path: Path) -> str:
    try:
        relative = path.resolve().relative_to(DATA_DIR.resolve())
    except ValueError:
        relative = Path(path.name)
    return "_".join(relative.with_suffix("").parts)


def _backup_database_name(path: Path) -> str | None:
    parts = path.stem.split("--")
    return parts[0] if len(parts) == 3 else None
