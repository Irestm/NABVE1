from __future__ import annotations

from core.config import settings
from core.voice import module_context

MODULE_NAME = "fitness"


def is_active() -> bool:
    return module_context.current(timeout_seconds=settings.fitness_context_timeout_seconds) == MODULE_NAME


def activate() -> None:
    module_context.activate(MODULE_NAME)


def deactivate() -> None:
    module_context.deactivate(MODULE_NAME)


def touch() -> None:
    module_context.touch()
