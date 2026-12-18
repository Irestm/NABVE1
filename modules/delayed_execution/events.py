from __future__ import annotations

from dataclasses import dataclass

from core.message_bus import Event


@dataclass(frozen=True)
class DelayedCommandFinished(Event):
    """Published once a postponed command has run, failed or been skipped.
    `message` is ready to be spoken, the same shape modules/timer's
    TimerFired uses."""

    task_id: int
    message: str
