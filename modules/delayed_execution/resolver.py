from __future__ import annotations

from core.voice.intent import Command, interpret
from core.voice.plugin_match import match_plugin_command
from modules.hardware_adaptive import command_classifier


_UNSCHEDULABLE = frozenset(
    {
        "start_board_game",
        "start_os_agent",
        "messaging_reply",
        "messaging_snooze",
        "run_task_plan",
        "ui_action",
    }
)


def resolve_command(remainder: str, language: str) -> Command | None:
    command = (
        interpret(remainder, language)
        or match_plugin_command(remainder)
        or command_classifier.match_system_command(remainder)
    )
    if command is None or command.name in _UNSCHEDULABLE:
        return None
    return command
