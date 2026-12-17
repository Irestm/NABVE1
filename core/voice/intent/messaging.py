from __future__ import annotations

import re

from core.voice.intent.rules import Rule, pattern_rule

_REPLY_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:ответь|ответить)\s*(.*)$"),
    "uk": re.compile(r"^(?:відповідай|відповісти)\s*(.*)$"),
    "en": re.compile(r"^reply\s*(.*)$"),
}

_SNOOZE_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:отложи|отложить)\s*(.*)$"),
    "uk": re.compile(r"^(?:відклади|відкласти)\s*(.*)$"),
    "en": re.compile(r"^(?:snooze|postpone)\s*(.*)$"),
}

_WATCH_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:следи за|отслеживай)\s+(.+)$"),
    "uk": re.compile(r"^(?:стеж за|відстежуй)\s+(.+)$"),
    "en": re.compile(r"^(?:watch|track)\s+(.+)$"),
}

_EDIT_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^отредактируй сообщение\s*(?:от\s+)?(.*)$"),
    "uk": re.compile(r"^відредагуй повідомлення\s*(?:від\s+)?(.*)$"),
    "en": re.compile(r"^edit\s+(?:the\s+)?message\s*(?:from\s+)?(.*)$"),
}

RULES: tuple[Rule, ...] = (
    pattern_rule("messaging_reply", _REPLY_PATTERNS, "raw_target"),
    pattern_rule("messaging_snooze", _SNOOZE_PATTERNS, "raw_text"),
    pattern_rule("messaging_watch_contact", _WATCH_PATTERNS, "raw_text"),
    pattern_rule("edit_pending_message", _EDIT_PATTERNS, "raw_target"),
)
