from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from modules.custom_commands.domain import ActionType, CustomCommand
from modules.custom_commands.repository import CustomCommandRepository


def test_unreadable_row_does_not_hide_the_other_commands(tmp_path: Path) -> None:
    connection = sqlite3.connect(tmp_path / "commands.db")
    connection.row_factory = sqlite3.Row
    repository = CustomCommandRepository(connection)
    for key in ("good", "broken"):
        repository.add(
            CustomCommand(
                id=key,
                trigger_phrase=key,
                action_type=ActionType.OPEN_LINK,
                action_payload={"url": "https://example.com"},
                created_at=datetime(2026, 12, 18),
            )
        )
    connection.execute("UPDATE custom_commands SET action_payload = '{' WHERE id = 'broken'")

    assert [command.id for command in repository.list_all()] == ["good"]
    connection.close()
