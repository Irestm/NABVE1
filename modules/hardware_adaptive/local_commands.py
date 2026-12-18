from __future__ import annotations

import re

from core.models import CommandDescriptor

_SERVICE_PREFIXES: tuple[str, ...] = (
    "ai_bridge_",
    "claude_cli_",
    "gesture_calibrate",
    "gesture_training",
    "password_",
    "plugin_agent_",
    "profile_",
    "wordpress_",
)
_SERVICE_COMMANDS: frozenset[str] = frozenset(
    {
        "click",
        "hardware_adaptive_status",
        "installer_click_button",
        "list_communication_styles",
        "move_mouse",
        "press_key",
        "read_docx_text",
        "read_xlsx_sheet",
        "run_command",
        "transcribe_recording",
        "type_text",
        "ui_action",
    }
)
_MAX_DESCRIPTION_LENGTH = 90
_PARAMETERS = re.compile(r"\([^()]*[a-z]+_?[a-z]*[^()]*\)")


def _shorten(description: str) -> str:
    if len(description) <= _MAX_DESCRIPTION_LENGTH:
        return description
    head = description[:_MAX_DESCRIPTION_LENGTH].rsplit(" ", 1)[0]
    parameters = _PARAMETERS.search(description)
    if parameters is None or parameters.end() <= len(head) or len(parameters.group()) > _MAX_DESCRIPTION_LENGTH:
        return head
    return f"{head} {parameters.group()}"


def shortlist(commands: list[CommandDescriptor]) -> list[CommandDescriptor]:
    """The commands worth offering to a small local model. With the full list
    the prompt outgrows its context window and the choice becomes random, so
    what nobody asks for in free words is left out and descriptions are cut,
    their parameters kept."""
    return [
        command.model_copy(update={"description": _shorten(command.description)})
        for command in commands
        if command.name not in _SERVICE_COMMANDS and not command.name.startswith(_SERVICE_PREFIXES)
    ]
