from __future__ import annotations

import re

from core.voice.intent.rules import Command, Patterns, Rule, Utterance, match_pattern, normalize, pattern_rule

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

_NOT_IN_NAMES = re.compile(r"[^\w\s'\-./\\~:+#@&]")
_TRAILING_PUNCTUATION = ".:-"
_PATH_SIGNS = ("/", "\\", "~")


def _as_written(target: str, text: str) -> str:
    """`target` with the hyphens and dots it has in `text`, which rules do
    not see: "gnome-calculator", "report_2.txt". A path keeps its case too."""
    words = text.split()
    for start in range(len(words)):
        tail = " ".join(words[start:])
        if normalize(tail).split() != target.split():
            continue
        kept = (word.rstrip(_TRAILING_PUNCTUATION) for word in _NOT_IN_NAMES.sub("", tail).split())
        written = " ".join(word for word in kept if word)
        return written if any(sign in written for sign in _PATH_SIGNS) else written.lower()
    return target


def _app_rule(command_name: str, patterns: Patterns) -> Rule:
    def rule(utterance: Utterance) -> Command | None:
        match = match_pattern(utterance, patterns)
        if match is None:
            return None
        return Command(name=command_name, params={"target": _as_written(match.group(1).strip(), utterance.text)})

    return rule


open_app: Rule = _app_rule("open_app", _OPEN_APP_PATTERNS)

close_app: Rule = _app_rule("close_app", _CLOSE_APP_PATTERNS)

act_on_screen: Rule = pattern_rule("ui_action", _UI_ACTION_PATTERNS, "raw_text")
