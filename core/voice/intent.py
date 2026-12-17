from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from core.voice.phrase_matching import fuzzy_contains_phrase, fuzzy_matches_any


@dataclass(frozen=True)
class Command:
    name: str
    params: dict[str, Any]


_OPEN_APP_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:открой|открою|откроем|открывай|запусти|запущу|запустим|запускай)\s+(.+)$"),
    "uk": re.compile(r"^(?:відкрий|відкрию|відкриємо|запусти|запущу|запустимо)\s+(.+)$"),
    "en": re.compile(r"^open\s+(.+)$"),
}

_SOFTWARE_INSTALL_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        r"^(?:установи|установить|поставь|инсталлируй|доустанови)\s+(?:мне\s+|нам\s+|себе\s+)?(?P<marker>программу\s+|приложение\s+|прогу\s+)?(?P<app>.+)$"
    ),
    "uk": re.compile(
        r"^(?:встанови|встановити|інсталюй)\s+(?:мені\s+|нам\s+|собі\s+)?(?P<marker>програму\s+|застосунок\s+|додаток\s+)?(?P<app>.+)$"
    ),
    "en": re.compile(r"^install\s+(?:me\s+)?(?P<marker>the\s+app\s+|app\s+|program\s+|software\s+)?(?P<app>.+)$"),
}

_INSTALLER_BUTTON_KINDS: dict[str, str] = {
    "далее": "next",
    "дальше": "next",
    "продолжить": "next",
    "next": "next",
    "continue": "next",
    "далі": "next",
    "установить": "install",
    "установи": "install",
    "инсталлировать": "install",
    "install": "install",
    "встановити": "install",
    "готово": "finish",
    "завершить": "finish",
    "finish": "finish",
    "done": "finish",
    "завершити": "finish",
    "принять": "accept",
    "согласен": "accept",
    "принимаю": "accept",
    "accept": "accept",
    "agree": "accept",
    "прийняти": "accept",
}
_INSTALLER_BUTTON_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^нажми(?:\s+кнопку)?\s+(?P<label>[\w'ії-]+)(?:\s+в\s+установщике)?$"),
    "uk": re.compile(r"^натисни(?:\s+кнопку)?\s+(?P<label>[\w'ії-]+)$"),
    "en": re.compile(r"^(?:click|press)\s+(?:the\s+)?(?P<label>[\w-]+)(?:\s+button)?$"),
}

_CLOSE_APP_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:закрой|закрою|закроем|закрывай|выйди из)\s+(.+)$"),
    "uk": re.compile(r"^(?:закрий|закрию|закриємо|вийди з)\s+(.+)$"),
    "en": re.compile(r"^(?:close|quit|exit)\s+(.+)$"),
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

_SCHEDULE_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:запиши в планировщик|добавь в планировщик|поставь напоминание|напомни мне)\s*(.*)$"),
    "uk": re.compile(r"^(?:запиши в планувальник|додай в планувальник|постав нагадування|нагадай мені)\s*(.*)$"),
    "en": re.compile(r"^(?:add to (?:the )?planner|schedule a reminder|remind me)\s*(.*)$"),
}

_UI_ACTION_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:нажми|нажать|кликни|клацни|тапни|напечатай|напиши|введи)\s+(?:на\s+)?(.+)$"),
    "uk": re.compile(r"^(?:натисни|клацни|надрукуй|введи)\s+(?:на\s+)?(.+)$"),
    "en": re.compile(r"^(?:click|tap|type|press)\s+(?:on\s+)?(.+)$"),
}

_MESSAGING_REPLY_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:ответь|ответить)\s*(.*)$"),
    "uk": re.compile(r"^(?:відповідай|відповісти)\s*(.*)$"),
    "en": re.compile(r"^reply\s*(.*)$"),
}

_MESSAGING_SNOOZE_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:отложи|отложить)\s*(.*)$"),
    "uk": re.compile(r"^(?:відклади|відкласти)\s*(.*)$"),
    "en": re.compile(r"^(?:snooze|postpone)\s*(.*)$"),
}

_MESSAGING_WATCH_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:следи за|отслеживай)\s+(.+)$"),
    "uk": re.compile(r"^(?:стеж за|відстежуй)\s+(.+)$"),
    "en": re.compile(r"^(?:watch|track)\s+(.+)$"),
}

_TEXT_EDIT_MESSAGE_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^отредактируй сообщение\s*(?:от\s+)?(.*)$"),
    "uk": re.compile(r"^відредагуй повідомлення\s*(?:від\s+)?(.*)$"),
    "en": re.compile(r"^edit\s+(?:the\s+)?message\s*(?:from\s+)?(.*)$"),
}

_CODE_ANALYSIS_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:проанализируй код|объясни код|проверь код)$"),
    "uk": re.compile(r"^(?:проаналізуй код|поясни код)$"),
    "en": re.compile(r"^(?:analyze|explain|review)\s+(?:the\s+)?code$"),
}

_YOUTUBE_SEARCH_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        r"^(?:включи|включим|найди|найду|найдём|открой|открою|откроем|запусти|запустим)\s+"
        r"(?:на\s+ютубе|в\s+ютубе|на\s+youtube)\s+(.+)$"
    ),
    "uk": re.compile(r"^(?:увімкни|знайди|відкрий|запусти)\s+(?:на\s+ютубі|на\s+youtube)\s+(.+)$"),
    "en": re.compile(r"^(?:play|find|open|search)\s+(.+?)\s+on\s+youtube$"),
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


def _contains_any_word(normalized: str, words: set[str]) -> bool:
    return any(word in normalized for word in words)


_WEATHER_TRIGGER_WORDS: dict[str, set[str]] = {
    "ru": {"погода", "погоду", "погоде", "погодка"},
    "uk": {"погода", "погоду", "погоді"},
    "en": {"weather"},
}

_WEATHER_WHEN_MARKERS: dict[str, dict[str, str]] = {
    "ru": {
        "послезавтра": "day_after_tomorrow",
        "завтра": "tomorrow",
        "позавчера": "day_before_yesterday",
        "вчера": "yesterday",
        "сегодня": "today",
    },
    "uk": {
        "післязавтра": "day_after_tomorrow",
        "завтра": "tomorrow",
        "позавчора": "day_before_yesterday",
        "вчора": "yesterday",
        "сьогодні": "today",
    },
    "en": {
        "day after tomorrow": "day_after_tomorrow",
        "tomorrow": "tomorrow",
        "day before yesterday": "day_before_yesterday",
        "yesterday": "yesterday",
        "today": "today",
    },
}

_WEATHER_RELATIVE_DAYS_PATTERNS: dict[str, tuple[re.Pattern[str], re.Pattern[str]]] = {
    "ru": (
        re.compile(r"через\s+(\d+)\s+(?:день|дня|дней)\b"),
        re.compile(r"(\d+)\s+(?:день|дня|дней)\s+назад\b"),
    ),
    "uk": (
        re.compile(r"через\s+(\d+)\s+дн\w*\b"),
        re.compile(r"(\d+)\s+дн\w*\s+тому\b"),
    ),
    "en": (
        re.compile(r"\bin\s+(\d+)\s+days?\b"),
        re.compile(r"(\d+)\s+days?\s+ago\b"),
    ),
}

_WEATHER_WHEN_PREPOSITIONS: dict[str, str] = {"ru": "на", "uk": "на", "en": "for"}

_WEATHER_CITY_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"(?:^|\s)(?:во|в|на)\s+([а-яё][а-яё\- ]*?)(?:\s+(?:сегодня|завтра|послезавтра))?$"),
    "uk": re.compile(r"(?:^|\s)(?:в|у|на)\s+([а-яіїєґ][а-яіїєґ\- ]*?)(?:\s+(?:сьогодні|завтра|післязавтра))?$"),
    "en": re.compile(r"(?:^|\s)in\s+([a-z][a-z\- ]*?)(?:\s+(?:today|tomorrow))?$"),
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

_SPOTIFY_SEARCH_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        r"^(?:включи|включим|найди|найду|найдём|открой|открою|откроем|запусти|запустим)\s+"
        r"(?:на\s+спотифае|на\s+spotify)\s+(.+)$"
    ),
    "uk": re.compile(r"^(?:увімкни|знайди|відкрий|запусти)\s+(?:на\s+спотіфаї|на\s+spotify)\s+(.+)$"),
    "en": re.compile(r"^(?:play|find|open|search)\s+(.+?)\s+on\s+spotify$"),
}

_SPOTIFY_VOLUME_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:поставь\s+)?громкост[ьи]\s+музык(?:и|у)(?:\s+на)?\s+(\d+)(?:\s*процент\w*)?$"),
    "uk": re.compile(r"^гучність\s+музики(?:\s+на)?\s+(\d+)(?:\s*відсотк\w*)?$"),
    "en": re.compile(r"^(?:set\s+)?(?:the\s+)?music\s+volume(?:\s+to)?\s+(\d+)(?:\s*percent)?$"),
}

_VOLUME_DEVICE_FILLER_RU = r"(?:\s+на\s+(?:ноутбуке|компьютере|ноуте|компе|телефоне))?"
_VOLUME_DEVICE_FILLER_UK = r"(?:\s+на\s+(?:ноутбуці|комп'ютері|телефоні))?"
_VOLUME_DEVICE_FILLER_EN = r"(?:\s+on\s+(?:the\s+)?(?:laptop|computer|pc|phone))?"

_SYSTEM_VOLUME_SET_TO_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        r"^(?:(?:поставь|сделай|установи|переключи|увеличь|увеличи|уменьши|убавь|прибавь|подними|повысь|"
        rf"понизь|сбавь)\s+)?(?:мне\s+)?громкост[ьи]{_VOLUME_DEVICE_FILLER_RU}\s+до\s+(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(
        rf"^(?:(?:постав|зроби|встанови|збільш\w*|підніми|зменш\w*|знизь)\s+)?гучність{_VOLUME_DEVICE_FILLER_UK}"
        rf"\s+до\s+(\d+)(?:\s*відсотк\w*)?$"
    ),
    "en": re.compile(
        rf"^(?:(?:set|increase|raise|decrease|lower)\s+)?(?:the\s+)?(?:system\s+)?volume{_VOLUME_DEVICE_FILLER_EN}"
        rf"\s+to\s+(\d+)(?:\s*percent)?$"
    ),
}

_SYSTEM_VOLUME_SET_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        rf"^(?:(?:поставь|сделай|установи|переключи)\s+)?(?:мне\s+)?громкост[ьи]{_VOLUME_DEVICE_FILLER_RU}"
        rf"\s+(?:на\s+)?(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(
        rf"^(?:(?:постав|зроби|встанови)\s+)?гучність{_VOLUME_DEVICE_FILLER_UK}\s+(?:на\s+)?(\d+)"
        rf"(?:\s*відсотк\w*)?$"
    ),
    "en": re.compile(
        rf"^(?:set\s+)?(?:the\s+)?(?:system\s+)?volume{_VOLUME_DEVICE_FILLER_EN}(?:\s+to)?\s+(\d+)(?:\s*percent)?$"
    ),
}

_SYSTEM_VOLUME_INCREASE_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        rf"^(?:увеличь|увеличи|прибавь|подними|повысь)\s+(?:мне\s+)?громкост[ьи]{_VOLUME_DEVICE_FILLER_RU}"
        rf"\s+на\s+(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(rf"^(?:збільш\w*|підніми)\s+гучність{_VOLUME_DEVICE_FILLER_UK}\s+на\s+(\d+)(?:\s*відсотк\w*)?$"),
    "en": re.compile(
        rf"^(?:increase|raise|turn\s+up)\s+(?:the\s+)?volume{_VOLUME_DEVICE_FILLER_EN}\s+by\s+(\d+)(?:\s*percent)?$"
    ),
}

_SYSTEM_VOLUME_DECREASE_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        rf"^(?:уменьши|убавь|сбавь|понизь)\s+(?:мне\s+)?громкост[ьи]{_VOLUME_DEVICE_FILLER_RU}"
        rf"\s+на\s+(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(rf"^(?:зменш\w*|знизь)\s+гучність{_VOLUME_DEVICE_FILLER_UK}\s+на\s+(\d+)(?:\s*відсотк\w*)?$"),
    "en": re.compile(
        rf"^(?:decrease|lower|turn\s+down)\s+volume{_VOLUME_DEVICE_FILLER_EN}\s+by\s+(\d+)(?:\s*percent)?$"
    ),
}

_SYSTEM_BRIGHTNESS_SET_TO_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        r"^(?:(?:поставь|сделай|установи|переключи|увеличь|увеличи|уменьши|убавь|прибавь|подними|повысь|"
        rf"понизь|сбавь)\s+)?(?:мне\s+)?яркост[ьи]{_VOLUME_DEVICE_FILLER_RU}\s+до\s+(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(
        rf"^(?:(?:постав|зроби|встанови|збільш\w*|підніми|зменш\w*|знизь)\s+)?яскравіст[ьі]{_VOLUME_DEVICE_FILLER_UK}"
        rf"\s+до\s+(\d+)(?:\s*відсотк\w*)?$"
    ),
    "en": re.compile(
        rf"^(?:(?:set|increase|raise|decrease|lower|dim)\s+)?(?:the\s+)?(?:screen\s+|display\s+)?brightness"
        rf"{_VOLUME_DEVICE_FILLER_EN}\s+to\s+(\d+)(?:\s*percent)?$"
    ),
}

_SYSTEM_BRIGHTNESS_SET_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        rf"^(?:(?:поставь|сделай|установи|переключи)\s+)?(?:мне\s+)?яркост[ьи]{_VOLUME_DEVICE_FILLER_RU}"
        rf"\s+(?:на\s+)?(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(
        rf"^(?:(?:постав|зроби|встанови)\s+)?яскравіст[ьі]{_VOLUME_DEVICE_FILLER_UK}\s+(?:на\s+)?(\d+)"
        rf"(?:\s*відсотк\w*)?$"
    ),
    "en": re.compile(
        rf"^(?:set\s+)?(?:the\s+)?(?:screen\s+|display\s+)?brightness{_VOLUME_DEVICE_FILLER_EN}"
        rf"(?:\s+to)?\s+(\d+)(?:\s*percent)?$"
    ),
}

_SYSTEM_BRIGHTNESS_INCREASE_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        rf"^(?:увеличь|увеличи|прибавь|подними|повысь|добавь)\s+(?:мне\s+)?яркост[ьи]{_VOLUME_DEVICE_FILLER_RU}"
        rf"\s+на\s+(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(
        rf"^(?:збільш\w*|підніми|додай)\s+яскравіст[ьі]{_VOLUME_DEVICE_FILLER_UK}\s+на\s+(\d+)(?:\s*відсотк\w*)?$"
    ),
    "en": re.compile(
        rf"^(?:increase|raise|turn\s+up)\s+(?:the\s+)?(?:screen\s+|display\s+)?brightness{_VOLUME_DEVICE_FILLER_EN}"
        rf"\s+by\s+(\d+)(?:\s*percent)?$"
    ),
}

_SYSTEM_BRIGHTNESS_DECREASE_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        rf"^(?:уменьши|убавь|сбавь|понизь|снизь)\s+(?:мне\s+)?яркост[ьи]{_VOLUME_DEVICE_FILLER_RU}"
        rf"\s+на\s+(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(rf"^(?:зменш\w*|знизь)\s+яскравіст[ьі]{_VOLUME_DEVICE_FILLER_UK}\s+на\s+(\d+)(?:\s*відсотк\w*)?$"),
    "en": re.compile(
        rf"^(?:decrease|lower|dim|turn\s+down)\s+(?:the\s+)?(?:screen\s+|display\s+)?brightness"
        rf"{_VOLUME_DEVICE_FILLER_EN}\s+by\s+(\d+)(?:\s*percent)?$"
    ),
}

_ASSISTANT_VOLUME_MARKER_RU = r"(?:свою|личную|твою|собственную)"
_ASSISTANT_VOLUME_MARKER_UK = r"(?:власну|особисту)"

_ASSISTANT_VOLUME_SET_TO_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        rf"^(?:(?:поставь|сделай|установи|переключи|увеличь|увеличи|уменьши|убавь|прибавь|подними|повысь|"
        rf"понизь|сбавь)\s+)?(?:мне\s+)?{_ASSISTANT_VOLUME_MARKER_RU}\s+громкост[ьи]\s+до\s+(\d+)"
        rf"(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(
        rf"^(?:(?:постав|зроби|встанови|збільш\w*|підніми|зменш\w*|знизь)\s+)?{_ASSISTANT_VOLUME_MARKER_UK}"
        rf"\s+гучність\s+до\s+(\d+)(?:\s*відсотк\w*)?$"
    ),
    "en": re.compile(
        r"^(?:(?:set|increase|raise|decrease|lower)\s+)?your(?:\s+own)?\s+volume\s+to\s+(\d+)(?:\s*percent)?$"
    ),
}

_ASSISTANT_VOLUME_SET_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        rf"^(?:(?:поставь|сделай|установи|переключи)\s+)?(?:мне\s+)?{_ASSISTANT_VOLUME_MARKER_RU}"
        rf"\s+громкост[ьи]\s+(?:на\s+)?(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(
        rf"^(?:(?:постав|зроби|встанови)\s+)?{_ASSISTANT_VOLUME_MARKER_UK}\s+гучність\s+(?:на\s+)?(\d+)"
        rf"(?:\s*відсотк\w*)?$"
    ),
    "en": re.compile(r"^(?:set\s+)?your(?:\s+own)?\s+volume(?:\s+to)?\s+(\d+)(?:\s*percent)?$"),
}

_ASSISTANT_VOLUME_INCREASE_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        rf"^(?:увеличь|увеличи|прибавь|подними|повысь)\s+(?:мне\s+)?{_ASSISTANT_VOLUME_MARKER_RU}"
        rf"\s+громкост[ьи]\s+на\s+(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(
        rf"^(?:збільш\w*|підніми)\s+{_ASSISTANT_VOLUME_MARKER_UK}\s+гучність\s+на\s+(\d+)(?:\s*відсотк\w*)?$"
    ),
    "en": re.compile(r"^(?:increase|raise|turn\s+up)\s+your(?:\s+own)?\s+volume\s+by\s+(\d+)(?:\s*percent)?$"),
}

_ASSISTANT_VOLUME_DECREASE_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        rf"^(?:уменьши|убавь|сбавь|понизь)\s+(?:мне\s+)?{_ASSISTANT_VOLUME_MARKER_RU}"
        rf"\s+громкост[ьи]\s+на\s+(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(
        rf"^(?:зменш\w*|знизь)\s+{_ASSISTANT_VOLUME_MARKER_UK}\s+гучність\s+на\s+(\d+)(?:\s*відсотк\w*)?$"
    ),
    "en": re.compile(r"^(?:decrease|lower|turn\s+down)\s+your(?:\s+own)?\s+volume\s+by\s+(\d+)(?:\s*percent)?$"),
}


_IMAGE_GENERATION_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"^(?:сгенерируй|сгенерируем|нарисуй|нарисуем)(?:\s+изображение|\s+картинку)?\s+(.+)$"),
    "uk": re.compile(r"^(?:згенеруй|намалюй)(?:\s+зображення|\s+картинку)?\s+(.+)$"),
    "en": re.compile(r"^(?:generate|draw)\s+(?:an?\s+)?(?:image|picture)\s+(?:of\s+)?(.+)$"),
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

_SHUTDOWN_PHRASES: dict[str, set[str]] = {
    "ru": {
        "выключи компьютер",
        "выключи пк",
        "выключи систему",
        "выруби компьютер",
        "вырубай компьютер",
        "отруби компьютер",
        "отрубай компьютер",
    },
    "uk": {"вимкни комп'ютер", "вимкни пк", "вируби комп'ютер"},
    "en": {"shut down", "shutdown", "shut down the computer", "turn off the computer"},
}

_LOCK_SCREEN_PHRASES: dict[str, set[str]] = {
    "ru": {
        "заблокируй компьютер",
        "заблокируй пк",
        "заблокируй систему",
        "заблокируй экран",
        "блокировка экрана",
        "поставь блокировку экрана",
    },
    "uk": {
        "заблокуй комп'ютер",
        "заблокуй пк",
        "заблокуй екран",
        "блокування екрана",
    },
    "en": {
        "lock screen",
        "lock my screen",
        "lock the workstation",
        "lock the session",
    },
}

_SUSPEND_PHRASES: dict[str, set[str]] = {
    "ru": {
        "переведи в спящий режим",
        "спящий режим",
        "режим сна",
        "уйти в сон",
        "уйди в сон",
        "усыпи",
    },
    "uk": {"режим сну", "переведи в сплячий режим", "приспати"},
    "en": {"go to sleep", "sleep mode", "suspend to ram"},
}

_POWER_PROFILE_PHRASES: dict[str, dict[str, str]] = {
    "ru": {
        "включи экономию энергии": "power-saver",
        "режим экономии энергии": "power-saver",
        "режим экономии": "power-saver",
        "энергосбережение": "power-saver",
        "экономный режим": "power-saver",
        "режим производительности": "performance",
        "максимальная производительность": "performance",
        "режим максимальной производительности": "performance",
        "производительный режим": "performance",
        "сбалансированный режим": "balanced",
        "сбалансированный режим питания": "balanced",
    },
    "uk": {
        "режим економії енергії": "power-saver",
        "режим продуктивності": "performance",
        "збалансований режим": "balanced",
    },
    "en": {
        "power saver mode": "power-saver",
        "battery saver mode": "power-saver",
        "performance mode": "performance",
        "balanced power mode": "balanced",
    },
}
_POWER_PROFILE_GET_PHRASES: dict[str, set[str]] = {
    "ru": {"какой режим питания", "какой профиль питания", "какой сейчас режим питания"},
    "uk": {"який режим живлення"},
    "en": {"what power profile", "which power mode"},
}

_RESTART_PHRASES: dict[str, set[str]] = {
    "ru": {
        "перезагрузи компьютер",
        "перезагрузи пк",
        "перезапусти компьютер",
        "ребутни компьютер",
    },
    "uk": {"перезавантаж комп'ютер", "перезавантаж пк"},
    "en": {"restart", "restart the computer", "reboot"},
}

_SHOW_WINDOW_PHRASES: dict[str, set[str]] = {
    "ru": {"покажи окно", "разверни окно", "открой интерфейс"},
    "uk": {"покажи вікно", "розгорни вікно", "відкрий інтерфейс"},
    "en": {"show window", "show the window", "expand window"},
}

_HIDE_WINDOW_PHRASES: dict[str, set[str]] = {
    "ru": {"скрой окно", "сверни окно", "спрячь окно"},
    "uk": {"сховай вікно", "згорни вікно"},
    "en": {"hide window", "hide the window", "minimize window"},
}

_CAPABILITIES_PHRASES: dict[str, set[str]] = {
    "ru": {
        "что ты умеешь",
        "что ты умеешь делать",
        "что ты можешь",
        "что умеешь",
        "какие у тебя команды",
        "расскажи что ты умеешь",
        "помощь",
    },
    "uk": {"що ти вмієш", "що ти можеш", "які в тебе команди", "допомога"},
    "en": {"what can you do", "what do you know how to do", "help", "list your commands"},
}

_BOARD_GAME_PHRASES: dict[str, set[str]] = {
    "ru": {
        "давай сыграем партию",
        "давай сыграем",
        "сыграем партию",
        "сыграем",
        "хочу поиграть",
        "хочу сыграть",
        "давай поиграем",
        "сыграем в шахматы",
        "давай сыграем в шахматы",
        "хочу сыграть в шахматы",
        "сыграем в шашки",
        "давай сыграем в шашки",
        "хочу сыграть в шашки",
    },
    "uk": {
        "давай зіграємо партію",
        "давай зіграємо",
        "зіграємо партію",
        "зіграємо",
        "хочу пограти",
        "хочу зіграти",
        "зіграємо в шахи",
        "зіграємо в шашки",
    },
    "en": {
        "let's play a game",
        "let's play chess",
        "let's play checkers",
        "i want to play chess",
        "i want to play checkers",
    },
}

_BOARD_GAME_KIND_MARKERS: dict[str, dict[str, str]] = {
    "ru": {"шахматы": "chess", "шашки": "checkers"},
    "uk": {"шахи": "chess", "шашки": "checkers"},
    "en": {"chess": "chess", "checkers": "checkers"},
}

AFFIRMATIVE_PHRASES: dict[str, set[str]] = {
    "ru": {
        "да",
        "ага",
        "угу",
        "ок",
        "окей",
        "давай",
        "конечно",
        "подтверждаю",
        "согласен",
        "согласна",
        "выполняй",
        "выключай",
        "перезагружай",
        "делай",
        "валяй",
        "хорошо",
        "ладно",
        "можно",
        "разумеется",
        "естественно",
        "верно",
        "точно",
        "так точно",
        "не вопрос",
        "поехали",
        "yes",
        "yeah",
        "sure",
        "ok",
        "okay",
    },
    "uk": {
        "так",
        "ага",
        "угу",
        "ок",
        "окей",
        "давай",
        "звісно",
        "підтверджую",
        "згоден",
        "згодна",
        "виконуй",
        "вимикай",
        "роби",
        "добре",
        "гаразд",
        "можна",
        "авжеж",
        "yes",
        "ok",
    },
    "en": {
        "yes",
        "yeah",
        "yep",
        "yup",
        "sure",
        "ok",
        "okay",
        "confirm",
        "confirmed",
        "do it",
        "go ahead",
        "of course",
        "absolutely",
        "right",
        "go",
    },
}

NEGATIVE_PHRASES: dict[str, set[str]] = {
    "ru": {
        "нет",
        "неа",
        "не надо",
        "не нужно",
        "не стоит",
        "не сейчас",
        "не выключай",
        "не делай",
        "отмена",
        "отмени",
        "отменить",
        "отставить",
        "стоп",
        "подожди",
        "погоди",
    },
    "uk": {"ні", "не треба", "не потрібно", "не вимикай", "скасуй", "скасувати", "відміна", "стоп", "зачекай"},
    "en": {"no", "nope", "don't", "do not", "cancel", "stop", "wait", "not now"},
}

STOP_PHRASES: dict[str, set[str]] = {
    "ru": {"стоп", "стой", "хватит", "тихо", "замолчи", "остановись", "отмена"},
    "uk": {"стоп", "досить", "тихо", "мовчи", "зупинись"},
    "en": {"stop", "quiet", "silence", "cancel", "stop it"},
}


def is_stop_command(text: str, language: str) -> bool:
    """Fuzzy, not exact set membership — same reasoning as is_affirmative
    below. This used to be the one holdout still doing a byte-for-byte
    comparison of the *entire* normalized utterance against STOP_PHRASES,
    which meant barge-in (see core/voice/barge_in.py's 1.2s rolling window)
    failed to recognize the stop word whenever the window also captured so
    much as one extra stray word alongside it (background noise, the tail
    of the assistant's own speech bleeding into the mic, ...) - a single
    word buried in a two-word transcription could never equal a one-word
    set member."""
    normalized = _normalize(text)
    if not normalized:
        return False
    return fuzzy_matches_any(normalized, STOP_PHRASES.get(language, set()))


RESIGN_PHRASES: dict[str, set[str]] = {
    "ru": {"сдаюсь", "я сдаюсь", "сдаться", "хочу сдаться"},
    "uk": {"здаюся", "я здаюся", "здатися"},
    "en": {"i resign", "i give up", "resign"},
}


def is_resign_command(text: str, language: str) -> bool:
    normalized = _normalize(text)
    if not normalized:
        return False
    return fuzzy_matches_any(normalized, RESIGN_PHRASES.get(language, set()))


_OS_AGENT_START_PHRASES: dict[str, set[str]] = {
    "ru": {"включи режим агента", "активируй режим агента"},
    "uk": {"увімкни режим агента", "активуй режим агента"},
    "en": {
        "turn on agent mode",
        "enable agent mode",
        "start agent mode",
        "activate agent mode",
    },
}

_DISCUSSION_START_PHRASES: dict[str, set[str]] = {
    "ru": {
        "давай подискутируем",
        "давай подискутируем втроём",
        "режим дискуссии",
        "включи режим дискуссии",
        "давай обсудим втроём",
    },
    "uk": {"давай подискутуємо", "режим дискусії", "увімкни режим дискусії"},
    "en": {"let's have a discussion", "discussion mode", "enable discussion mode"},
}

_GESTURE_TRIGGER_WORDS: dict[str, tuple[str, ...]] = {
    "ru": ("жест", "жестам", "жестов", "жесты"),
    "uk": ("жест",),
    "en": ("gesture", "hand control"),
}
_GESTURE_STOP_MARKERS: dict[str, tuple[str, ...]] = {
    "ru": ("выключ", "отключ", "хватит", "прекрат", "убери"),
    "uk": ("вимкни", "досить", "прибери"),
    "en": ("disable", "turn off", "stop", "quit"),
}
_GESTURE_CALIBRATE_MARKERS: dict[str, tuple[str, ...]] = {
    "ru": ("калибр",),
    "uk": ("калібр",),
    "en": ("calibrat",),
}

_FITNESS_START_PHRASES: dict[str, set[str]] = {
    "ru": {
        "перейди в фитнес трекер",
        "открой фитнес трекер",
        "включи режим отслеживания фитнеса",
        "открой модуль спорта",
        "запусти дневник тренировок",
    },
    "uk": {
        "перейди в фітнес трекер",
        "відкрий фітнес трекер",
        "увімкни режим відстеження фітнесу",
    },
    "en": {
        "open the fitness tracker",
        "switch to fitness tracking mode",
        "activate fitness tracking mode",
    },
}

_FITNESS_EXIT_PHRASES: dict[str, set[str]] = {
    "ru": {
        "выйди из фитнес трекера",
        "закончи с отслеживанием фитнеса",
        "вернись в обычный режим работы",
        "хватит про фитнес",
        "хватит про спорт",
    },
    "uk": {"вийди з фітнес трекера", "досить про фітнес"},
    "en": {"exit fitness tracker", "stop tracking fitness", "leave fitness mode"},
}


def is_fitness_exit_command(text: str, language: str) -> bool:
    normalized = _normalize(text)
    if not normalized:
        return False
    return fuzzy_matches_any(normalized, _FITNESS_EXIT_PHRASES.get(language, set()))


_FIGMA_TRIGGER_WORDS: dict[str, tuple[str, ...]] = {
    "ru": ("в фигме", "в figma", "фигма", "фигму", "слой", "фрейм", "прямоугольник"),
    "en": ("in figma", "figma", "layer", "frame", "rectangle"),
}


def _mentions_figma(normalized: str, language: str) -> bool:
    return any(word in normalized for word in _FIGMA_TRIGGER_WORDS.get(language, ()))


def _normalize(text: str) -> str:
    return re.sub(r"[^\w\s']", "", text, flags=re.UNICODE).strip().lower()


def interpret(text: str, language: str) -> Command | None:
    normalized = _normalize(text)
    if not normalized:
        return None

    if fuzzy_matches_any(normalized, _LOCK_SCREEN_PHRASES.get(language, set())):
        return Command(name="lock_screen", params={})

    if fuzzy_matches_any(normalized, _SUSPEND_PHRASES.get(language, set())):
        return Command(name="suspend", params={})

    if fuzzy_matches_any(normalized, _POWER_PROFILE_GET_PHRASES.get(language, set())):
        return Command(name="get_power_profile", params={})

    for phrase, mode in _POWER_PROFILE_PHRASES.get(language, {}).items():
        if fuzzy_contains_phrase(normalized, phrase):
            return Command(name="set_power_profile", params={"mode": mode})

    if fuzzy_matches_any(normalized, _SHUTDOWN_PHRASES.get(language, set())):
        return Command(name="shutdown", params={})

    if fuzzy_matches_any(normalized, _RESTART_PHRASES.get(language, set())):
        return Command(name="restart", params={})

    installer_button_pattern = _INSTALLER_BUTTON_PATTERNS.get(language)
    if installer_button_pattern:
        button_match = installer_button_pattern.match(normalized)
        if button_match:
            kind = _INSTALLER_BUTTON_KINDS.get(button_match.group("label").strip().lower())
            if kind is not None:
                return Command(name="installer_click_button", params={"button": kind})

    install_pattern = _SOFTWARE_INSTALL_PATTERNS.get(language)
    if install_pattern:
        install_match = install_pattern.match(normalized)
        if install_match:
            app = install_match.group("app").strip()
            has_marker = bool(install_match.group("marker"))
            from modules.software_installer import package_map

            if app and (has_marker or package_map.resolve(app) is not None):
                return Command(name="software_install", params={"app": app})

    if normalized in _SHOW_WINDOW_PHRASES.get(language, set()):
        return Command(name="show_window", params={})

    if normalized in _HIDE_WINDOW_PHRASES.get(language, set()):
        return Command(name="hide_window", params={})

    if normalized in _CAPABILITIES_PHRASES.get(language, set()):
        return Command(name="list_capabilities", params={"language": language})

    if _contains_any_word(normalized, _WEATHER_TRIGGER_WORDS.get(language, set())):
        when = "today"
        when_marker = ""
        for marker, value in _WEATHER_WHEN_MARKERS.get(language, {}).items():
            if marker in normalized:
                when = value
                when_marker = marker
                break
        if not when_marker:
            forward_pattern, backward_pattern = _WEATHER_RELATIVE_DAYS_PATTERNS.get(language, (None, None))
            forward_match = forward_pattern.search(normalized) if forward_pattern else None
            backward_match = backward_pattern.search(normalized) if backward_pattern else None
            if forward_match:
                when = forward_match.group(1)
                when_marker = forward_match.group(0)
            elif backward_match:
                when = f"-{backward_match.group(1)}"
                when_marker = backward_match.group(0)
        city = ""
        city_pattern = _WEATHER_CITY_PATTERNS.get(language)
        if city_pattern:
            text_for_city = normalized
            if when_marker:
                preposition = _WEATHER_WHEN_PREPOSITIONS.get(language, "")
                optional_preposition = rf"(?:{re.escape(preposition)}\s+)?" if preposition else ""
                text_for_city = re.sub(rf"{optional_preposition}{re.escape(when_marker)}\b", " ", text_for_city)
                text_for_city = re.sub(r"\s+", " ", text_for_city).strip()
            city_match = city_pattern.search(text_for_city)
            if city_match:
                city = city_match.group(1).strip()
        return Command(name="weather_get", params={"city": city, "when": when})

    assistant_set_to_pattern = _ASSISTANT_VOLUME_SET_TO_PATTERNS.get(language)
    if assistant_set_to_pattern:
        assistant_set_to_match = assistant_set_to_pattern.match(normalized)
        if assistant_set_to_match:
            return Command(name="set_assistant_volume", params={"percent": assistant_set_to_match.group(1)})

    assistant_increase_pattern = _ASSISTANT_VOLUME_INCREASE_PATTERNS.get(language)
    if assistant_increase_pattern:
        assistant_increase_match = assistant_increase_pattern.match(normalized)
        if assistant_increase_match:
            return Command(name="change_assistant_volume", params={"delta_percent": assistant_increase_match.group(1)})

    assistant_decrease_pattern = _ASSISTANT_VOLUME_DECREASE_PATTERNS.get(language)
    if assistant_decrease_pattern:
        assistant_decrease_match = assistant_decrease_pattern.match(normalized)
        if assistant_decrease_match:
            return Command(
                name="change_assistant_volume",
                params={"delta_percent": f"-{assistant_decrease_match.group(1)}"},
            )

    assistant_set_pattern = _ASSISTANT_VOLUME_SET_PATTERNS.get(language)
    if assistant_set_pattern:
        assistant_set_match = assistant_set_pattern.match(normalized)
        if assistant_set_match:
            return Command(name="set_assistant_volume", params={"percent": assistant_set_match.group(1)})

    set_to_pattern = _SYSTEM_VOLUME_SET_TO_PATTERNS.get(language)
    if set_to_pattern:
        set_to_match = set_to_pattern.match(normalized)
        if set_to_match:
            return Command(name="set_volume", params={"percent": set_to_match.group(1)})

    increase_pattern = _SYSTEM_VOLUME_INCREASE_PATTERNS.get(language)
    if increase_pattern:
        increase_match = increase_pattern.match(normalized)
        if increase_match:
            return Command(name="change_volume", params={"delta_percent": increase_match.group(1)})

    decrease_pattern = _SYSTEM_VOLUME_DECREASE_PATTERNS.get(language)
    if decrease_pattern:
        decrease_match = decrease_pattern.match(normalized)
        if decrease_match:
            return Command(name="change_volume", params={"delta_percent": f"-{decrease_match.group(1)}"})

    set_volume_pattern = _SYSTEM_VOLUME_SET_PATTERNS.get(language)
    if set_volume_pattern:
        set_volume_match = set_volume_pattern.match(normalized)
        if set_volume_match:
            return Command(name="set_volume", params={"percent": set_volume_match.group(1)})

    brightness_set_to_pattern = _SYSTEM_BRIGHTNESS_SET_TO_PATTERNS.get(language)
    if brightness_set_to_pattern:
        brightness_set_to_match = brightness_set_to_pattern.match(normalized)
        if brightness_set_to_match:
            return Command(name="set_brightness", params={"percent": brightness_set_to_match.group(1)})

    brightness_increase_pattern = _SYSTEM_BRIGHTNESS_INCREASE_PATTERNS.get(language)
    if brightness_increase_pattern:
        brightness_increase_match = brightness_increase_pattern.match(normalized)
        if brightness_increase_match:
            return Command(name="change_brightness", params={"delta_percent": brightness_increase_match.group(1)})

    brightness_decrease_pattern = _SYSTEM_BRIGHTNESS_DECREASE_PATTERNS.get(language)
    if brightness_decrease_pattern:
        brightness_decrease_match = brightness_decrease_pattern.match(normalized)
        if brightness_decrease_match:
            return Command(
                name="change_brightness",
                params={"delta_percent": f"-{brightness_decrease_match.group(1)}"},
            )

    brightness_set_pattern = _SYSTEM_BRIGHTNESS_SET_PATTERNS.get(language)
    if brightness_set_pattern:
        brightness_set_match = brightness_set_pattern.match(normalized)
        if brightness_set_match:
            return Command(name="set_brightness", params={"percent": brightness_set_match.group(1)})

    if fuzzy_matches_any(normalized, _BOARD_GAME_PHRASES.get(language, set())):
        kind = ""
        for marker, game in _BOARD_GAME_KIND_MARKERS.get(language, {}).items():
            if marker in normalized:
                kind = game
                break
        return Command(name="start_board_game", params={"game": kind})

    if any(word in normalized for word in _GESTURE_TRIGGER_WORDS.get(language, ())):
        if any(m in normalized for m in _GESTURE_CALIBRATE_MARKERS.get(language, ())):
            return Command(name="gesture_calibrate", params={})
        if any(m in normalized for m in _GESTURE_STOP_MARKERS.get(language, ())):
            return Command(name="gesture_stop", params={})
        return Command(name="gesture_start", params={})

    if fuzzy_matches_any(normalized, _OS_AGENT_START_PHRASES.get(language, set())):
        return Command(name="start_os_agent", params={})

    if fuzzy_matches_any(normalized, _DISCUSSION_START_PHRASES.get(language, set())):
        return Command(name="start_discussion", params={})

    if fuzzy_matches_any(normalized, _FITNESS_START_PHRASES.get(language, set())):
        return Command(name="fitness_activate_context", params={})

    youtube_search_pattern = _YOUTUBE_SEARCH_PATTERNS.get(language)
    if youtube_search_pattern:
        youtube_search_match = youtube_search_pattern.match(normalized)
        if youtube_search_match:
            return Command(name="youtube_search_and_play", params={"query": youtube_search_match.group(1).strip()})

    spotify_search_pattern = _SPOTIFY_SEARCH_PATTERNS.get(language)
    if spotify_search_pattern:
        spotify_search_match = spotify_search_pattern.match(normalized)
        if spotify_search_match:
            return Command(name="spotify_search_and_play", params={"query": spotify_search_match.group(1).strip()})

    if fuzzy_matches_any(normalized, _PAUSE_VERB_PHRASES.get(language, set())):
        if _contains_any_word(normalized, _VIDEO_QUALIFIER_WORDS.get(language, set())):
            return Command(name="youtube_pause", params={})
        if _contains_any_word(normalized, _MUSIC_QUALIFIER_WORDS.get(language, set())):
            return Command(name="spotify_pause", params={})
        return Command(name="media_pause", params={})

    if fuzzy_matches_any(normalized, _RESUME_VERB_PHRASES.get(language, set())):
        if _contains_any_word(normalized, _VIDEO_QUALIFIER_WORDS.get(language, set())):
            return Command(name="youtube_resume", params={})
        if _contains_any_word(normalized, _MUSIC_QUALIFIER_WORDS.get(language, set())):
            return Command(name="spotify_resume", params={})
        return Command(name="media_resume", params={})

    if fuzzy_matches_any(normalized, _NEXT_VERB_PHRASES.get(language, set())):
        if _contains_any_word(normalized, _VIDEO_QUALIFIER_WORDS.get(language, set())):
            return Command(name="youtube_next", params={})
        if _contains_any_word(normalized, _MUSIC_QUALIFIER_WORDS.get(language, set())):
            return Command(name="spotify_next", params={})
        return Command(name="media_next", params={})

    spotify_volume_pattern = _SPOTIFY_VOLUME_PATTERNS.get(language)
    if spotify_volume_pattern:
        spotify_volume_match = spotify_volume_pattern.match(normalized)
        if spotify_volume_match:
            return Command(name="spotify_set_volume", params={"percent": spotify_volume_match.group(1)})

    image_generation_pattern = _IMAGE_GENERATION_PATTERNS.get(language)
    if image_generation_pattern:
        image_generation_match = image_generation_pattern.match(normalized)
        if image_generation_match:
            return Command(name="generate_image", params={"prompt": image_generation_match.group(1).strip()})

    seek_forward_pattern = _YOUTUBE_SEEK_FORWARD_PATTERNS.get(language)
    if seek_forward_pattern:
        seek_forward_match = seek_forward_pattern.match(normalized)
        if seek_forward_match:
            seconds = int(seek_forward_match.group(1)) if seek_forward_match.group(1) else _YOUTUBE_DEFAULT_SEEK_SECONDS
            return Command(name="youtube_seek", params={"offset_seconds": str(seconds)})

    seek_backward_pattern = _YOUTUBE_SEEK_BACKWARD_PATTERNS.get(language)
    if seek_backward_pattern:
        seek_backward_match = seek_backward_pattern.match(normalized)
        if seek_backward_match:
            seconds = (
                int(seek_backward_match.group(1)) if seek_backward_match.group(1) else _YOUTUBE_DEFAULT_SEEK_SECONDS
            )
            return Command(name="youtube_seek", params={"offset_seconds": str(-seconds)})

    volume_pattern = _YOUTUBE_VOLUME_PATTERNS.get(language)
    if volume_pattern:
        volume_match = volume_pattern.match(normalized)
        if volume_match:
            return Command(name="youtube_set_volume", params={"percent": volume_match.group(1)})

    speed_pattern = _YOUTUBE_SPEED_PATTERNS.get(language)
    if speed_pattern:
        speed_match = speed_pattern.match(normalized)
        if speed_match:
            return Command(name="youtube_set_speed", params={"rate": str(int(speed_match.group(1)) / 100)})

    schedule_pattern = _SCHEDULE_PATTERNS.get(language)
    if schedule_pattern:
        schedule_match = schedule_pattern.match(normalized)
        if schedule_match:
            return Command(name="schedule_event", params={"raw_text": schedule_match.group(1).strip()})

    media_verb_pattern = _MEDIA_VERB_PATTERNS.get(language)
    media_kind_pattern = _MEDIA_KIND_PATTERNS.get(language)
    if media_verb_pattern and media_kind_pattern:
        verb_match = media_verb_pattern.match(normalized)
        if verb_match:
            remainder = verb_match.group(1)
            kind_match = media_kind_pattern.search(remainder)
            if kind_match:
                kind = _MEDIA_KIND_BY_WORD.get(kind_match.group(1), "video")
                query = remainder[kind_match.end() :].strip()
                return Command(name="open_media", params={"kind": kind, "query": query})

    close_pattern = _CLOSE_APP_PATTERNS.get(language)
    if close_pattern:
        close_match = close_pattern.match(normalized)
        if close_match:
            return Command(name="close_app", params={"target": close_match.group(1).strip()})

    ui_action_pattern = _UI_ACTION_PATTERNS.get(language)
    if ui_action_pattern:
        ui_action_match = ui_action_pattern.match(normalized)
        if ui_action_match:
            return Command(name="ui_action", params={"raw_text": ui_action_match.group(1).strip()})

    reply_pattern = _MESSAGING_REPLY_PATTERNS.get(language)
    if reply_pattern:
        reply_match = reply_pattern.match(normalized)
        if reply_match:
            return Command(name="messaging_reply", params={"raw_target": reply_match.group(1).strip()})

    snooze_pattern = _MESSAGING_SNOOZE_PATTERNS.get(language)
    if snooze_pattern:
        snooze_match = snooze_pattern.match(normalized)
        if snooze_match:
            return Command(name="messaging_snooze", params={"raw_text": snooze_match.group(1).strip()})

    watch_pattern = _MESSAGING_WATCH_PATTERNS.get(language)
    if watch_pattern:
        watch_match = watch_pattern.match(normalized)
        if watch_match:
            return Command(name="messaging_watch_contact", params={"raw_text": watch_match.group(1).strip()})

    text_edit_pattern = _TEXT_EDIT_MESSAGE_PATTERNS.get(language)
    if text_edit_pattern:
        text_edit_match = text_edit_pattern.match(normalized)
        if text_edit_match:
            return Command(name="edit_pending_message", params={"raw_target": text_edit_match.group(1).strip()})

    code_analysis_pattern = _CODE_ANALYSIS_PATTERNS.get(language)
    if code_analysis_pattern and code_analysis_pattern.match(normalized):
        return Command(name="analyze_active_editor", params={})

    if _mentions_figma(normalized, language):
        return Command(name="figma_command", params={"text": text})

    pattern = _OPEN_APP_PATTERNS.get(language)
    if pattern:
        match = pattern.match(normalized)
        if match:
            return Command(name="open_app", params={"target": match.group(1).strip()})

    return None


def is_affirmative(text: str, language: str) -> bool:
    """Fuzzy, not exact set membership — this gates real actions
    (dangerous-command confirmation, "did you mean X?" resolution), so a
    confirmation shouldn't silently fail just because the user said "да,
    давай" or "ну да" instead of a byte-for-byte "да". Known trade-off: an
    idiom where an affirmative word doesn't mean agreement ("да ладно" as
    disbelief, not "yes") could misfire — accepted because the reported,
    everyday failure mode was the opposite (a clear yes not being
    recognized), not a false confirmation."""
    normalized = _normalize(text)
    if not normalized:
        return False
    if is_negative(normalized, language):
        return False
    return fuzzy_matches_any(normalized, AFFIRMATIVE_PHRASES.get(language, set()) | AFFIRMATIVE_PHRASES["ru"])


def is_negative(text: str, language: str) -> bool:
    """An explicit refusal always wins over any agreement word in the same
    reply ("да нет, не надо"), so background speech can't turn a "нет" into
    a confirmation. Checked with exact word boundaries rather than fuzzily:
    short words like "нет"/"не" sit too close to common noise transcriptions."""
    normalized = f" {' '.join(_normalize(text).split())} "
    phrases = NEGATIVE_PHRASES.get(language, set()) | NEGATIVE_PHRASES["ru"]
    return any(f" {phrase} " in normalized for phrase in phrases)
