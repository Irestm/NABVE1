from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

ONBOARDING_COMPLETE_KEY = "__onboarding_complete__"
ASSISTANT_NAME_KEY = "assistant_name"
COMMUNICATION_STYLE_KEY = "communication_style"
STOP_WORD_KEY = "stop_word"
WAKE_PHRASE_KEY = "wake_phrase"
CUSTOM_COMMANDS_REQUIRE_CONFIRMATION_KEY = "custom_commands_require_confirmation"
BREATH_EFFECT_KEY = "breath_effect_enabled"
DELAY_EFFECT_ENABLED_KEY = "delay_effect_enabled"
DELAY_SECONDS_KEY = "delay_seconds"
VOICE_FX_MODE_KEY = "voice_fx_mode"
ASSISTANT_VOLUME_KEY = "assistant_volume"
ABOUT_ME_KEY = "about_me"
CITY_KEY = "city"
GENDER_KEY = "gender"
DEFAULT_GENDER = "male"
CONFIRMATION_PHRASE_ENABLED_KEY = "confirmation_phrase_enabled"

EPISODIC_TTL_DAYS = 30
EPISODIC_MAX_FACTS = 50


class FactCategory(str, Enum):
    CORE = "core"
    EPISODIC = "episodic"


@dataclass
class ProfileFact:
    key: str
    value: str
    category: FactCategory = FactCategory.CORE
    importance: float = 1.0
    learned_at: datetime = None  # type: ignore[assignment]
    last_used_at: datetime = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        now = datetime.now(timezone.utc)
        if self.learned_at is None:
            self.learned_at = now
        if self.last_used_at is None:
            self.last_used_at = self.learned_at

    def touch(self) -> None:
        self.last_used_at = datetime.now(timezone.utc)

    def retention_score(self) -> float:
        """Lower means "forget me sooner". Combines how important the fact
        was judged to be with how recently it was last relevant, so a
        frequently-referenced low-importance fact can outlive a
        never-reused higher-importance one, and vice versa."""
        age_hours = max(
            (datetime.now(timezone.utc) - self.last_used_at).total_seconds() / 3600.0, 0.0
        )
        recency_weight = 1.0 / (1.0 + age_hours / 24.0)
        return self.importance * recency_weight
