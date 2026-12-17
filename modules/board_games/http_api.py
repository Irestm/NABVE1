from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException

from core.models import BoardGameMoveRequest, BoardGameStartRequest, BoardGameStateResponse, LegalMoveSquares
from modules.board_games import announce as board_games_announce
from modules.board_games import service_layer as board_games_service_layer
from modules.board_games import ui_session as board_games_ui_session
from modules.board_games.domain import Difficulty as BoardGameDifficulty
from modules.board_games.domain import GameKind

router = APIRouter()


def _board_game_state_response(
    session: Any,
    *,
    last_player_move: str | None = None,
    last_engine_move: str | None = None,
    last_engine_move_from: str | None = None,
    last_engine_move_to: str | None = None,
    mistake_message: str | None = None,
) -> BoardGameStateResponse:
    is_over = board_games_service_layer.is_over(session)
    legal_move_squares = (
        []
        if is_over
        else [
            LegalMoveSquares(from_square=from_sq, to_square=to_sq, label=label)
            for from_sq, to_sq, label in board_games_service_layer.legal_moves_with_squares(session)
        ]
    )
    return BoardGameStateResponse(
        kind=session.kind.value,
        difficulty=session.difficulty.value if session.difficulty else None,
        board_svg=board_games_service_layer.render_svg(session),
        legal_moves=[] if is_over else board_games_service_layer.legal_move_labels(session),
        legal_move_squares=legal_move_squares,
        is_over=is_over,
        is_check=board_games_service_layer.is_check(session),
        result=board_games_service_layer.result_string(session) if is_over else None,
        last_player_move=last_player_move,
        last_engine_move=last_engine_move,
        last_engine_move_from=last_engine_move_from,
        last_engine_move_to=last_engine_move_to,
        mistake_message=mistake_message,
    )


def _parse_board_game_kind(raw: str) -> GameKind:
    try:
        return GameKind(raw)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unknown game kind: {raw}") from None


def _parse_board_game_difficulty(raw: str | None) -> BoardGameDifficulty | None:
    if raw is None:
        return None
    try:
        return BoardGameDifficulty(raw)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unknown difficulty: {raw}") from None


@router.post("/api/boardgames/start", response_model=BoardGameStateResponse)
async def start_board_game(request: BoardGameStartRequest) -> BoardGameStateResponse:
    kind = _parse_board_game_kind(request.kind)
    difficulty = _parse_board_game_difficulty(request.difficulty)
    session = await asyncio.to_thread(board_games_ui_session.start, kind, difficulty)
    return _board_game_state_response(session)


@router.get("/api/boardgames/current", response_model=BoardGameStateResponse | None)
async def get_current_board_game() -> BoardGameStateResponse | None:
    session = board_games_ui_session.current()
    if session is None:
        return None
    return _board_game_state_response(session)


@router.post("/api/boardgames/move", response_model=BoardGameStateResponse)
async def play_board_game_move(request: BoardGameMoveRequest) -> BoardGameStateResponse:
    try:
        session = board_games_ui_session.require_current()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    legal = board_games_service_layer.legal_move_labels(session)
    if request.notation not in legal:
        raise HTTPException(status_code=400, detail=f"Illegal move: {request.notation}")

    judgement = await asyncio.to_thread(board_games_service_layer.apply_player_move, session, request.notation)
    mistake_message = board_games_announce.mistake_text(judgement) if judgement.was_mistake else None

    if board_games_service_layer.is_over(session):
        return _board_game_state_response(session, last_player_move=request.notation, mistake_message=mistake_message)

    await asyncio.sleep(0.6)
    engine_move = await asyncio.to_thread(board_games_service_layer.apply_engine_move, session)
    return _board_game_state_response(
        session,
        last_player_move=request.notation,
        last_engine_move=engine_move.notation,
        last_engine_move_from=engine_move.from_square,
        last_engine_move_to=engine_move.to_square,
        mistake_message=mistake_message,
    )


@router.post("/api/boardgames/finish")
async def finish_board_game() -> dict[str, str]:
    summary = await asyncio.to_thread(board_games_ui_session.finish)
    if summary is None:
        return {"message": "Игра не была начата."}
    return {"message": board_games_announce.result_text(summary.result_string)}
