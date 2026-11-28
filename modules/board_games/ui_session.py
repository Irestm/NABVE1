from __future__ import annotations

from core.logger import get_logger
from modules.board_games import service_layer
from modules.board_games.domain import Difficulty, GameKind, GameSummary

logger = get_logger(__name__)

_current: service_layer.GameSession | None = None


def start(kind: GameKind, difficulty: Difficulty | None = None) -> service_layer.GameSession:
    global _current
    if _current is not None:
        service_layer.finish(_current)
    _current = service_layer.start_game(kind, difficulty)
    return _current


def current() -> service_layer.GameSession | None:
    return _current


def require_current() -> service_layer.GameSession:
    if _current is None:
        raise RuntimeError("Игра ещё не начата — сначала нажмите «Шахматы» или «Шашки».")
    return _current


def finish() -> GameSummary | None:
    global _current
    if _current is None:
        return None
    summary = service_layer.finish(_current)
    _current = None
    return summary
