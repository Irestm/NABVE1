from __future__ import annotations

from core.state import state_manager
from core.voice.flows.turn import FlowResult, VoiceTurn
from core.voice.intent import Command, is_resign_command
from modules.board_games import announce, service_layer, ui_session
from modules.board_games import messages as board_msg
from modules.board_games.domain import GameKind


def _ask_which_game(turn: VoiceTurn) -> str | None:
    """None if interrupted, "" if the answer named neither game."""
    answer = turn.ask_free_text(announce.which_game_prompt())
    if answer is None:
        return None
    answer = answer.lower()
    if "шашк" in answer:
        return "checkers"
    if "шахмат" in answer:
        return "chess"
    return ""


def start_game(command: Command, turn: VoiceTurn) -> FlowResult:
    """ "start_board_game": starts a game and announces it. There is no
    dispatcher command behind this — the whole game runs through
    modules.board_games.ui_session. Moves then arrive as ordinary
    utterances (see claim_utterance), not inside a captive loop, so the
    board updates after every half-move."""
    game = command.params.get("game", "")
    if game not in ("chess", "checkers"):
        answer = _ask_which_game(turn)
        if answer is None:
            return None, True
        if not answer:
            return None, turn.say_not_understood()
        game = answer

    kind = GameKind(game)
    session = ui_session.start(kind)
    state_manager.request_image(service_layer.render_svg(session))
    return None, turn.say(announce.game_started_text(kind))


def claim_utterance(text: str, turn: VoiceTurn) -> Command | None:
    """Lets a bare move ("пешка е3") apply without a trigger phrase while
    ui_session has a game in progress — the same singleton the REST API and
    BoardGamesPanel.tsx use, so it is exactly the game the user is looking
    at, however it was started.

    Returns None when no game is active or nothing confidently matches a
    move: an unrelated command said while a game happens to be open
    ("открой браузер") must keep working normally."""
    session = ui_session.current()
    if session is None:
        return None
    if is_resign_command(text, turn.response_language):
        return Command(name="board_game_resign", params={})
    notation = turn.run(service_layer.resolve_player_move(session, text))
    if notation is None:
        return None
    return Command(name="board_game_apply_move", params={"notation": notation})


def apply_move(command: Command, turn: VoiceTurn) -> FlowResult:
    """Applies a move already resolved by claim_utterance and lets the
    engine reply, pushing the updated board after each half-move."""
    session = ui_session.require_current()
    notation = command.params["notation"]

    service_layer.apply_player_move(session, notation)
    state_manager.request_image(service_layer.render_svg(session))
    if service_layer.is_over(session):
        return None, finish_game(turn)

    engine_move = service_layer.apply_engine_move(session)
    state_manager.request_image(service_layer.render_svg(session))

    parts = [turn.text(board_msg.YOU_PLAYED, notation=notation), announce.engine_move_text(engine_move.notation)]
    if service_layer.is_check(session):
        parts.append(announce.check_text())
    interrupted = turn.say(" ".join(parts))

    if service_layer.is_over(session):
        return None, finish_game(turn) or interrupted
    return None, interrupted


def resign(command: Command, turn: VoiceTurn) -> FlowResult:
    return None, finish_game(turn, resigned=True)


def finish_game(turn: VoiceTurn, *, resigned: bool = False) -> bool:
    """Ends the current game (releasing the chess engine subprocess, if
    any) and speaks the result and the mistake summary. Returns whether that
    was interrupted; a no-op if there is no active game."""
    summary = ui_session.finish()
    if summary is None:
        return False
    state_manager.request_image(summary.board_svg)
    lines = [announce.game_stopped_text()] if resigned else []
    lines.append(announce.result_text(summary.result_string))
    lines.append(announce.summary_intro_text(len(summary.mistakes)))
    lines.extend(announce.mistake_text(mistake) for mistake in summary.mistakes)
    return turn.say(" ".join(lines))
