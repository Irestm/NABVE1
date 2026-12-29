from __future__ import annotations

from pathlib import Path

from core.config import DATA_DIR
from core.uow import SqliteUnitOfWork
from modules.flashcards.migrations import migrate
from modules.flashcards.repository import (
    AttemptRepository,
    CardRepository,
    GameRepository,
    PausedRepository,
    SetRepository,
    StreakRepository,
)

FLASHCARDS_DB_PATH: Path = DATA_DIR / "flashcards.db"


class FlashcardsUnitOfWork(SqliteUnitOfWork):
    sets: SetRepository
    cards: CardRepository
    attempts: AttemptRepository
    paused: PausedRepository
    game: GameRepository
    streak: StreakRepository

    def __init__(self, db_path: Path | None = None) -> None:
        super().__init__(db_path or FLASHCARDS_DB_PATH)

    def __enter__(self) -> FlashcardsUnitOfWork:
        super().__enter__()
        migrate(self.connection)
        self.sets = SetRepository(self.connection)
        self.cards = CardRepository(self.connection)
        self.attempts = AttemptRepository(self.connection)
        self.paused = PausedRepository(self.connection)
        self.game = GameRepository(self.connection)
        self.streak = StreakRepository(self.connection)
        return self

    def lock(self) -> None:
        self.connection.execute("BEGIN IMMEDIATE")
