from __future__ import annotations

import re

from core.voice.intent.rules import Rule, pattern_rule

_SCHEDULE_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:запиши в планировщик|добавь в планировщик|поставь напоминание|напомни мне)\s*(.*)$"),
    "uk": re.compile(r"^(?:запиши в планувальник|додай в планувальник|постав нагадування|нагадай мені)\s*(.*)$"),
    "en": re.compile(r"^(?:add to (?:the )?planner|schedule a reminder|remind me)\s*(.*)$"),
}

schedule_event: Rule = pattern_rule("schedule_event", _SCHEDULE_PATTERNS, "raw_text")
