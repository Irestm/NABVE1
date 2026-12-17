"""Rule-based recognition of voice commands: one module per topic, each
holding its phrases in every language next to the rules that use them, and
interpreter.py putting the rules in order. A new phrase goes into its
topic's module; a new topic also needs a line in interpreter.py."""

from __future__ import annotations

from core.voice.intent.interpreter import interpret
from core.voice.intent.replies import (
    is_affirmative,
    is_fitness_exit_command,
    is_negative,
    is_resign_command,
    is_stop_command,
)
from core.voice.intent.rules import Command

__all__ = [
    "Command",
    "interpret",
    "is_affirmative",
    "is_fitness_exit_command",
    "is_negative",
    "is_resign_command",
    "is_stop_command",
]
