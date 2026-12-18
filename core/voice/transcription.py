from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    detected_language: str | None
    language_probability: float
    device: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "detected_language": self.detected_language,
            "language_probability": self.language_probability,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> TranscriptionResult:
        return cls(
            text=str(raw.get("text", "")),
            detected_language=raw.get("detected_language"),
            language_probability=float(raw.get("language_probability", 0.0)),
            device=raw.get("device"),
        )


@dataclass(frozen=True)
class RecognitionOptions:
    """How to listen for commands, by language: a model other than the
    configured one and what it is told to expect."""

    models: dict[str, str] = field(default_factory=dict)
    hints: dict[str, str] = field(default_factory=dict)

    def model_for(self, language: str | None) -> str | None:
        """Before the language is known, a better model is better for all."""
        return self.models.get(language) if language is not None else next(iter(self.models.values()), None)


EMPTY_TRANSCRIPTION = TranscriptionResult(text="", detected_language=None, language_probability=0.0)
