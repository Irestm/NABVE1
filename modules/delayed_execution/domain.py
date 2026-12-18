from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Any


class DelayedCommandStatus(str, Enum):
    PENDING = "pending"
    DONE = "done"
    CANCELLED = "cancelled"
    FAILED = "failed"
    SKIPPED = "skipped"


OVERDUE_GRACE = timedelta(minutes=2)


@dataclass
class DelayedCommand:
    command_name: str
    command_params: dict[str, Any]
    run_at: datetime
    original_text: str
    pre_confirmed: bool = False
    status: DelayedCommandStatus = DelayedCommandStatus.PENDING
    id: int | None = None
    created_at: datetime | None = None

    def is_due(self, now: datetime) -> bool:
        return self.status is DelayedCommandStatus.PENDING and now >= self.run_at

    def is_missed(self, now: datetime) -> bool:
        """Its time passed while nothing was running — the backend was off or
        the laptop asleep. Running it late could shut the computer down hours
        after the user stopped expecting it, so such a task is never run."""
        return self.is_due(now) and now - self.run_at > OVERDUE_GRACE
