from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

Role = Literal["user", "assistant"]
Source = Literal["voice", "text"]


@dataclass(frozen=True)
class ConversationTurn:
    timestamp: str
    role: Role
    text: str
    source: Source

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "role": self.role,
            "text": self.text,
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> ConversationTurn:
        return cls(
            timestamp=str(raw["timestamp"]),
            role=raw["role"],
            text=str(raw["text"]),
            source=raw["source"],
        )
