from __future__ import annotations

import re

from core.voice.intent.rules import (
    Command,
    Patterns,
    Phrases,
    Rule,
    Utterance,
    contains_any,
    match_pattern,
    pattern_rule,
    says_any,
)

_YOUTUBE_SEARCH_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        r"^(?:включи|включим|найди|найду|найдём|открой|открою|откроем|запусти|запустим)\s+"
        r"(?:на\s+ютубе|в\s+ютубе|на\s+youtube)\s+(.+)$"
    ),
    "uk": re.compile(r"^(?:увімкни|знайди|відкрий|запусти)\s+(?:на\s+ютубі|на\s+youtube)\s+(.+)$"),
    "en": re.compile(r"^(?:play|find|open|search)\s+(.+?)\s+on\s+youtube$"),
}

_SPOTIFY_SEARCH_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        r"^(?:включи|включим|найди|найду|найдём|открой|открою|откроем|запусти|запустим)\s+"
        r"(?:на\s+спотифае|на\s+spotify)\s+(.+)$"
    ),
    "uk": re.compile(r"^(?:увімкни|знайди|відкрий|запусти)\s+(?:на\s+спотіфаї|на\s+spotify)\s+(.+)$"),
    "en": re.compile(r"^(?:play|find|open|search)\s+(.+?)\s+on\s+spotify$"),
}

_PAUSE_VERB_PHRASES: dict[str, set[str]] = {
    "ru": {"пауза", "поставь на паузу"},
    "uk": {"пауза", "постав на паузу"},
    "en": {"pause"},
}

_RESUME_VERB_PHRASES: dict[str, set[str]] = {
    "ru": {"продолжи", "играй", "сними с паузы"},
    "uk": {"продовжуй", "грай"},
    "en": {"resume", "continue"},
}

_NEXT_VERB_PHRASES: dict[str, set[str]] = {
    "ru": {"следующее"},
    "uk": {"наступне"},
    "en": {"next"},
}

_VIDEO_QUALIFIER_WORDS: dict[str, set[str]] = {
    "ru": {"видео", "ютуб", "youtube"},
    "uk": {"відео", "ютуб", "youtube"},
    "en": {"video", "youtube"},
}

_MUSIC_QUALIFIER_WORDS: dict[str, set[str]] = {
    "ru": {"музык", "трек", "песн", "спотифа", "spotify"},
    "uk": {"музик", "трек", "пісн", "спотифа", "spotify"},
    "en": {"music", "track", "song", "spotify"},
}

_SPOTIFY_VOLUME_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:поставь\s+)?громкост[ьи]\s+музык(?:и|у)(?:\s+на)?\s+(\d+)(?:\s*процент\w*)?$"),
    "uk": re.compile(r"^гучність\s+музики(?:\s+на)?\s+(\d+)(?:\s*відсотк\w*)?$"),
    "en": re.compile(r"^(?:set\s+)?(?:the\s+)?music\s+volume(?:\s+to)?\s+(\d+)(?:\s*percent)?$"),
}

_YOUTUBE_SEEK_FORWARD_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^перемотай(?:\s+видео)?\s+вперёд(?:\s+на\s+(\d+)\s*секунд\w*)?$"),
    "uk": re.compile(r"^перемотай(?:\s+відео)?\s+вперед(?:\s+на\s+(\d+)\s*секунд\w*)?$"),
    "en": re.compile(r"^(?:seek|skip)(?:\s+the\s+video)?\s+forward(?:\s+(\d+)\s*seconds?)?$"),
}

_YOUTUBE_SEEK_BACKWARD_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^перемотай(?:\s+видео)?\s+назад(?:\s+на\s+(\d+)\s*секунд\w*)?$"),
    "uk": re.compile(r"^перемотай(?:\s+відео)?\s+назад(?:\s+на\s+(\d+)\s*секунд\w*)?$"),
    "en": re.compile(r"^(?:seek|skip)(?:\s+the\s+video)?\s+back(?:ward)?(?:\s+(\d+)\s*seconds?)?$"),
}

_YOUTUBE_DEFAULT_SEEK_SECONDS = 10

_YOUTUBE_VOLUME_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:поставь\s+)?громкост[ьи]\s+видео(?:\s+на)?\s+(\d+)(?:\s*процент\w*)?$"),
    "uk": re.compile(r"^гучність\s+відео(?:\s+на)?\s+(\d+)(?:\s*відсотк\w*)?$"),
    "en": re.compile(r"^(?:set\s+)?(?:the\s+)?video\s+volume(?:\s+to)?\s+(\d+)(?:\s*percent)?$"),
}

_YOUTUBE_SPEED_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:поставь\s+)?скорость\s+видео(?:\s+на)?\s+(\d+)(?:\s*процент\w*)?$"),
    "uk": re.compile(r"^швидкість\s+відео(?:\s+на)?\s+(\d+)(?:\s*відсотк\w*)?$"),
    "en": re.compile(r"^(?:set\s+)?(?:the\s+)?video\s+speed(?:\s+to)?\s+(\d+)(?:\s*percent)?$"),
}

_MEDIA_VERB_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        r"^(?:включи|включим|включай|открой|открою|откроем|открывай|"
        r"запусти|запущу|запустим|запускай|поставь|поставим|ставь)\s+(.+)$"
    ),
    "uk": re.compile(
        r"^(?:увімкни|увімкнемо|відкрий|відкрию|відкриємо|запусти|запущу|запустимо|постав|поставимо)\s+(.+)$"
    ),
    "en": re.compile(r"^(?:play|open)\s+(.+)$"),
}

_MEDIA_KIND_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"\b(музыку|песню|видео|фильм)\b"),
    "uk": re.compile(r"\b(музику|пісню|відео|фільм)\b"),
    "en": re.compile(r"\b(music|a song|video|a movie)\b"),
}

_MEDIA_KIND_BY_WORD: dict[str, str] = {
    "музыку": "music",
    "песню": "music",
    "музику": "music",
    "пісню": "music",
    "music": "music",
    "a song": "music",
    "видео": "video",
    "фильм": "video",
    "відео": "video",
    "фільм": "video",
    "video": "video",
    "a movie": "video",
}


def _transport_rule(action: str, phrases: Phrases) -> Rule:
    """ "Пауза" goes to whatever is playing unless the user named the player
    ("поставь видео на паузу")."""

    def rule(utterance: Utterance) -> Command | None:
        if not says_any(utterance, phrases):
            return None
        player = "media"
        if contains_any(utterance, _VIDEO_QUALIFIER_WORDS):
            player = "youtube"
        elif contains_any(utterance, _MUSIC_QUALIFIER_WORDS):
            player = "spotify"
        return Command(name=f"{player}_{action}", params={})

    return rule


def _seek_rule(patterns: Patterns, direction: int) -> Rule:
    def rule(utterance: Utterance) -> Command | None:
        match = match_pattern(utterance, patterns)
        if match is None:
            return None
        seconds = int(match.group(1)) if match.group(1) else _YOUTUBE_DEFAULT_SEEK_SECONDS
        return Command(name="youtube_seek", params={"offset_seconds": str(direction * seconds)})

    return rule


def _set_youtube_speed(utterance: Utterance) -> Command | None:
    match = match_pattern(utterance, _YOUTUBE_SPEED_PATTERNS)
    if match is None:
        return None
    return Command(name="youtube_set_speed", params={"rate": str(int(match.group(1)) / 100)})


def open_media(utterance: Utterance) -> Command | None:
    """ "Включи музыку" or "открой видео с котиками". Has to be tried before
    the general "открой ..." rule."""
    match = match_pattern(utterance, _MEDIA_VERB_PATTERNS)
    if match is None:
        return None
    remainder = match.group(1)
    kind_match = _MEDIA_KIND_PATTERNS[utterance.language].search(remainder)
    if kind_match is None:
        return None
    kind = _MEDIA_KIND_BY_WORD[kind_match.group(1)]
    return Command(name="open_media", params={"kind": kind, "query": remainder[kind_match.end() :].strip()})


RULES: tuple[Rule, ...] = (
    pattern_rule("youtube_search_and_play", _YOUTUBE_SEARCH_PATTERNS, "query"),
    pattern_rule("spotify_search_and_play", _SPOTIFY_SEARCH_PATTERNS, "query"),
    _transport_rule("pause", _PAUSE_VERB_PHRASES),
    _transport_rule("resume", _RESUME_VERB_PHRASES),
    _transport_rule("next", _NEXT_VERB_PHRASES),
    pattern_rule("spotify_set_volume", _SPOTIFY_VOLUME_PATTERNS, "percent"),
    _seek_rule(_YOUTUBE_SEEK_FORWARD_PATTERNS, 1),
    _seek_rule(_YOUTUBE_SEEK_BACKWARD_PATTERNS, -1),
    pattern_rule("youtube_set_volume", _YOUTUBE_VOLUME_PATTERNS, "percent"),
    _set_youtube_speed,
)
