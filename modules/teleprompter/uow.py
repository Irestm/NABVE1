from __future__ import annotations

from pathlib import Path

from core.config import DATA_DIR
from core.uow import SqliteUnitOfWork
from modules.teleprompter.migrations import migrate
from modules.teleprompter.repository import ScriptRepository, SettingsRepository

TELEPROMPTER_DB_PATH: Path = DATA_DIR / "teleprompter.db"


class TeleprompterUnitOfWork(SqliteUnitOfWork):
    scripts: ScriptRepository
    settings: SettingsRepository

    def __init__(self, db_path: Path | None = None) -> None:
        super().__init__(db_path or TELEPROMPTER_DB_PATH)

    def __enter__(self) -> TeleprompterUnitOfWork:
        super().__enter__()
        migrate(self.connection)
        self.scripts = ScriptRepository(self.connection)
        self.settings = SettingsRepository(self.connection)
        return self
