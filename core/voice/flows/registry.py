from __future__ import annotations

from collections.abc import Callable

from core.voice.flows import (
    board_games,
    code_analysis,
    discussion,
    fitness,
    launching,
    messaging,
    os_agent,
    scheduling,
    screen_actions,
)
from core.voice.flows.turn import FlowResult, VoiceTurn
from core.voice.intent import Command

CommandFlow = Callable[[Command, VoiceTurn], FlowResult]
UtteranceClaim = Callable[[str, VoiceTurn], Command | None]

COMMAND_FLOWS: dict[str, CommandFlow] = {
    "analyze_active_editor": code_analysis.analyze_active_editor,
    "board_game_apply_move": board_games.apply_move,
    "board_game_resign": board_games.resign,
    "edit_pending_message": messaging.edit_pending,
    "fitness_activate_context": fitness.activate,
    "fitness_utterance": fitness.handle_utterance,
    "messaging_reply": messaging.reply,
    "messaging_snooze": messaging.snooze,
    "messaging_watch_contact": messaging.watch_contact,
    "open_app": launching.open_app,
    "open_media": launching.open_media,
    "os_agent_run_task": os_agent.run_task,
    "run_task_plan": screen_actions.perform_task_plan,
    "schedule_event": scheduling.schedule_event,
    "start_board_game": board_games.start_game,
    "start_discussion": discussion.start,
    "start_os_agent": os_agent.start,
    "stop_os_agent": os_agent.stop,
    "ui_action": screen_actions.perform_ui_action,
}
"""Scenarios that run before a command is dispatched. A flow returns
(command, interrupted): a command — possibly rewritten with resolved
parameters — still has to be dispatched, None means the flow has handled
everything itself or given up."""

UTTERANCE_CLAIMS: tuple[UtteranceClaim, ...] = (
    board_games.claim_utterance,
    os_agent.claim_utterance,
    fitness.claim_utterance,
)
"""Modes that get a look at an utterance before the normal interpreter, in
priority order. Each returns None when its mode isn't active."""
