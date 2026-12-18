from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, ValidationError

from core.config import DATA_DIR
from core.logger import get_logger
from core.migrations import (
    VERSION_TABLE,
    BackupInfo,
    backup_dir,
    create_backup,
    database_name,
    list_backups,
    restore_backup,
    rotate_backups,
)

logger = get_logger(__name__)

_DATABASE_PATTERNS = ("*.db", "*/*.db")
_PENDING_FILE = "pending_restore.json"
_RESULT_FILE = "last_restore.json"


class BackupNotFoundError(LookupError):
    pass


class BackupDamagedError(RuntimeError):
    pass


class BackupMismatchError(BackupDamagedError):
    pass


class PendingRestore(BaseModel):
    restore_id: str
    backup: str


class RestoreResult(BaseModel):
    restore_id: str
    backup: str
    finished_at: datetime
    error: str | None = None


def databases() -> dict[str, Path]:
    """Every database of the assistant by the name its backups carry."""
    skipped = backup_dir().resolve()
    return {
        database_name(path): path
        for pattern in _DATABASE_PATTERNS
        for path in sorted(DATA_DIR.glob(pattern))
        if path.parent.resolve() != skipped
    }


def restorable_backups() -> list[BackupInfo]:
    known = databases()
    return [backup for backup in list_backups() if backup.database in known]


def create_manual_backups() -> list[str]:
    """Copies the databases with the user's data. The ones in subfolders are
    request counters that are not worth keeping."""
    created: list[str] = []
    for path in sorted(DATA_DIR.glob("*.db")):
        created.append(create_backup(path, "manual").name)
        rotate_backups(database_name(path))
    logger.info("Created %d manual backup(s)", len(created))
    return created


def request_restore(backup_name: str) -> str:
    """Remembers what to restore; the next start does it, while nothing
    else has the database open."""
    backup = _find(backup_name)
    _check_integrity(backup.path)
    _check_matches(backup.path, databases()[backup.database])
    pending = PendingRestore(restore_id=uuid.uuid4().hex, backup=backup_name)
    _state_file(_PENDING_FILE).write_text(pending.model_dump_json(), encoding="utf-8")
    logger.info("Restore of %s is scheduled for the next start", backup_name)
    return pending.restore_id


def last_restore() -> RestoreResult | None:
    try:
        return RestoreResult.model_validate_json(_state_file(_RESULT_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def apply_pending_restore() -> None:
    """Called once at startup. The request is removed before the attempt, so
    a restore that fails is not repeated on every start."""
    request = _state_file(_PENDING_FILE)
    try:
        raw = request.read_text(encoding="utf-8", errors="replace")
        request.unlink()
    except FileNotFoundError:
        return
    except OSError:
        logger.exception("Could not read the restore request")
        return
    try:
        pending = PendingRestore.model_validate_json(raw)
    except ValidationError:
        logger.exception("The restore request is damaged")
        return
    error: str | None = None
    try:
        _restore(_find(pending.backup))
    except Exception as failure:
        logger.exception("Restoring %s failed", pending.backup)
        error = str(failure) or type(failure).__name__
    result = RestoreResult(
        restore_id=pending.restore_id, backup=pending.backup, finished_at=datetime.now().astimezone(), error=error
    )
    try:
        _state_file(_RESULT_FILE).write_text(result.model_dump_json(), encoding="utf-8")
    except OSError:
        logger.exception("Could not save the restore result")


def recover_damaged_databases() -> list[str]:
    """Called once at startup, before anything opens a database. A damaged
    one is moved next to the backups, and its newest sound copy takes its
    place; without such a copy the module starts with an empty database."""
    recovered: list[str] = []
    for name, path in databases().items():
        if _is_healthy(path):
            continue
        logger.error("Database %s is damaged", path.name)
        try:
            _set_aside(path)
        except OSError:
            logger.exception("Could not move the damaged %s aside", path.name)
            continue
        for backup in list_backups(name):
            try:
                _check_integrity(backup.path)
                restore_backup(backup.path, path)
            except Exception:
                logger.exception("Backup %s cannot replace the damaged %s", backup.path.name, path.name)
                path.unlink(missing_ok=True)
                continue
            recovered.append(backup.path.name)
            break
        else:
            logger.warning("No sound backup of %s; it starts empty", path.name)
    return recovered


def _is_healthy(path: Path) -> bool:
    try:
        connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
        try:
            verdict = connection.execute("PRAGMA quick_check").fetchone()
        finally:
            connection.close()
    except sqlite3.OperationalError:
        logger.exception("%s is busy or cannot be opened; leaving it in place", path.name)
        return True
    except sqlite3.DatabaseError:
        logger.exception("Integrity check of %s failed", path.name)
        return False
    return verdict is not None and verdict[0] == "ok"


def _restore(backup: BackupInfo) -> None:
    """Old copies are rotated only afterwards: the one being restored may be
    the oldest."""
    _check_integrity(backup.path)
    target = databases()[backup.database]
    _check_matches(backup.path, target)
    try:
        create_backup(target, "before_restore")
    except sqlite3.DatabaseError as error:
        if isinstance(error, sqlite3.OperationalError):
            raise
        _set_aside(target)
    restore_backup(backup.path, target)
    rotate_backups(backup.database)


def _set_aside(path: Path) -> None:
    """A damaged database can be neither copied nor overwritten through
    sqlite; it is kept next to the backups."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir().mkdir(parents=True, exist_ok=True)
    for suffix in ("", "-wal", "-shm"):
        part = path.with_name(path.name + suffix)
        if part.exists():
            part.replace(backup_dir() / f"{database_name(path)}--{stamp}.damaged{suffix}")
    logger.warning("%s is damaged; moved it to the backup folder", path.name)


def _check_integrity(path: Path) -> None:
    try:
        connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro&immutable=1", uri=True)
        try:
            verdict = connection.execute("PRAGMA quick_check").fetchone()
        finally:
            connection.close()
    except sqlite3.DatabaseError as error:
        raise BackupDamagedError("Резервная копия повреждена.") from error
    if verdict is None or verdict[0] != "ok":
        raise BackupDamagedError("Резервная копия повреждена.")


def _user_tables(path: Path) -> set[str]:
    connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        rows = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    finally:
        connection.close()
    return {str(name) for (name,) in rows if not str(name).startswith("sqlite_") and name != VERSION_TABLE}


def _check_matches(backup_path: Path, target: Path) -> None:
    """A copy without the user's tables, or one that shares no table with
    the database it would replace, belongs to something else."""
    backup_tables = _user_tables(backup_path)
    if not backup_tables:
        raise BackupMismatchError("Резервная копия пустая.")
    try:
        target_tables = _user_tables(target)
    except sqlite3.DatabaseError:
        logger.warning("%s cannot be read; restoring without comparing tables", target.name)
        return
    if target_tables and not backup_tables & target_tables:
        raise BackupMismatchError("Резервная копия от другой базы данных.")


def _find(backup_name: str) -> BackupInfo:
    for backup in restorable_backups():
        if backup.path.name == backup_name:
            return backup
    raise BackupNotFoundError("Такой резервной копии нет.")


def _state_file(name: str) -> Path:
    return backup_dir() / name
