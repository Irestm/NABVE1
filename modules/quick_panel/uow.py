from __future__ import annotations

from pathlib import Path

from core.config import DATA_DIR
from core.uow import SqliteUnitOfWork
from modules.quick_panel.migrations import migrate
from modules.quick_panel.repository import PinRepository

QUICK_PANEL_DB_PATH: Path = DATA_DIR / "quick_panel.db"


class QuickPanelUnitOfWork(SqliteUnitOfWork):
    pins: PinRepository

    def __init__(self, db_path: Path | None = None) -> None:
        super().__init__(db_path or QUICK_PANEL_DB_PATH)

    def __enter__(self) -> QuickPanelUnitOfWork:
        super().__enter__()
        migrate(self.connection)
        self.pins = PinRepository(self.connection)
        return self
