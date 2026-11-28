from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any


class DelayedCommandStatus(str, Enum):
    PENDING = "pending"
    DONE = "done"
    CANCELLED = "cancelled"
    FAILED = "failed"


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
