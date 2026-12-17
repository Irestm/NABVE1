from __future__ import annotations

from core.i18n import plural, t
from core.voice import gender as gender_module
from modules.board_games import messages as msg
from modules.board_games.domain import GameKind, MoveJudgement

_ONGOING_RESULTS = {"*", "-"}


def which_game_prompt() -> str:
    return t(msg.WHICH_GAME)


def game_started_text(kind: GameKind) -> str:
    return t(msg.STARTED, game=t(msg.GAME_NAMES[kind]))


def your_turn_prompt() -> str:
    return t(msg.YOUR_TURN)


def engine_move_text(notation: str) -> str:
    return t(msg.ENGINE_MOVE, notation=notation)


def check_text() -> str:
    return t(msg.CHECK)


def move_not_understood_text() -> str:
    return gender_module.pick(t(msg.MOVE_NOT_UNDERSTOOD_MALE), t(msg.MOVE_NOT_UNDERSTOOD_FEMALE))


def game_stopped_text() -> str:
    return t(msg.STOPPED)


def result_text(result_string: str) -> str:
    if result_string in _ONGOING_RESULTS:
        return t(msg.ONGOING)
    if result_string == "1-0":
        return t(msg.PLAYER_WON)
    if result_string == "0-1":
        return t(msg.ENGINE_WON)
    return t(msg.DRAW)


def mistake_text(judgement: MoveJudgement) -> str:
    assert judgement.was_mistake and judgement.better_move is not None
    return t(msg.BETTER_MOVE, notation=judgement.notation, better=judgement.better_move)


def summary_intro_text(mistake_count: int) -> str:
    found = gender_module.pick(t(msg.FOUND_MALE), t(msg.FOUND_FEMALE))
    if mistake_count == 0:
        return t(msg.REVIEW_CLEAN, found=found)
    if mistake_count == 1:
        return t(msg.REVIEW_ONE, found=found)
    return t(msg.REVIEW_MANY, found=found, count=mistake_count, moves=plural(msg.MOVES, mistake_count))
