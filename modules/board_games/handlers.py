from __future__ import annotations

import asyncio
from typing import Any

from core.dispatcher import CommandDispatcher
from core.i18n import t
from modules.board_games import messages as msg
from modules.board_games import ui_session
from modules.board_games.domain import GameKind

_GAME_LABELS: dict[GameKind, str] = {
    GameKind.CHESS: "Шахматы",
    GameKind.CHECKERS: "Шашки",
}
_GAME_BY_LABEL: dict[str, GameKind] = {label: kind for kind, label in _GAME_LABELS.items()}


async def _handle_start_board_game(params: dict[str, Any]) -> dict[str, Any]:
    label = params.get("game", _GAME_LABELS[GameKind.CHESS])
    kind = _GAME_BY_LABEL.get(label, GameKind.CHESS)
    await asyncio.to_thread(ui_session.start, kind)
    return {"message": t(msg.STARTED_IN_WINDOW, game=t(msg.GAME_NAMES[kind]))}


def register_commands(dispatcher: CommandDispatcher) -> None:
    dispatcher.register(
        "start_board_game",
        _handle_start_board_game,
        dangerous=False,
        description="Начать новую партию (шахматы или шашки) против движка — игрок всегда ходит первым.",
    )
