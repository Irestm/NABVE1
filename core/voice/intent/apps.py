from __future__ import annotations

import re

from core.voice.intent.rules import Rule, pattern_rule

_OPEN_APP_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:открой|открою|откроем|открывай|запусти|запущу|запустим|запускай)\s+(.+)$"),
    "uk": re.compile(r"^(?:відкрий|відкрию|відкриємо|запусти|запущу|запустимо)\s+(.+)$"),
    "en": re.compile(r"^open\s+(.+)$"),
}

_CLOSE_APP_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:закрой|закрою|закроем|закрывай|выйди из)\s+(.+)$"),
    "uk": re.compile(r"^(?:закрий|закрию|закриємо|вийди з)\s+(.+)$"),
    "en": re.compile(r"^(?:close|quit|exit)\s+(.+)$"),
}

_UI_ACTION_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:нажми|нажать|кликни|клацни|тапни|напечатай|напиши|введи)\s+(?:на\s+)?(.+)$"),
    "uk": re.compile(r"^(?:натисни|клацни|надрукуй|введи)\s+(?:на\s+)?(.+)$"),
    "en": re.compile(r"^(?:click|tap|type|press)\s+(?:on\s+)?(.+)$"),
}

open_app: Rule = pattern_rule("open_app", _OPEN_APP_PATTERNS, "target")

close_app: Rule = pattern_rule("close_app", _CLOSE_APP_PATTERNS, "target")

act_on_screen: Rule = pattern_rule("ui_action", _UI_ACTION_PATTERNS, "raw_text")
