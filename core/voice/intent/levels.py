from __future__ import annotations

import re

from core.voice.intent.rules import Patterns, Rule, pattern_rule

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

_DEVICE_FILLER_RU = r"(?:\s+на\s+(?:ноутбуке|компьютере|ноуте|компе|телефоне))?"

_DEVICE_FILLER_UK = r"(?:\s+на\s+(?:ноутбуці|комп'ютері|телефоні))?"

_DEVICE_FILLER_EN = r"(?:\s+on\s+(?:the\s+)?(?:laptop|computer|pc|phone))?"

_SYSTEM_VOLUME_SET_TO_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        r"^(?:(?:поставь|сделай|установи|переключи|увеличь|увеличи|уменьши|убавь|прибавь|подними|повысь|"
        rf"понизь|сбавь)\s+)?(?:мне\s+)?громкост[ьи]{_DEVICE_FILLER_RU}\s+до\s+(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(
        rf"^(?:(?:постав|зроби|встанови|збільш\w*|підніми|зменш\w*|знизь)\s+)?гучність{_DEVICE_FILLER_UK}"
        rf"\s+до\s+(\d+)(?:\s*відсотк\w*)?$"
    ),
    "en": re.compile(
        rf"^(?:(?:set|increase|raise|decrease|lower)\s+)?(?:the\s+)?(?:system\s+)?volume{_DEVICE_FILLER_EN}"
        rf"\s+to\s+(\d+)(?:\s*percent)?$"
    ),
}

_SYSTEM_VOLUME_INCREASE_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        rf"^(?:увеличь|увеличи|прибавь|подними|повысь)\s+(?:мне\s+)?громкост[ьи]{_DEVICE_FILLER_RU}"
        rf"\s+на\s+(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(rf"^(?:збільш\w*|підніми)\s+гучність{_DEVICE_FILLER_UK}\s+на\s+(\d+)(?:\s*відсотк\w*)?$"),
    "en": re.compile(
        rf"^(?:increase|raise|turn\s+up)\s+(?:the\s+)?volume{_DEVICE_FILLER_EN}\s+by\s+(\d+)(?:\s*percent)?$"
    ),
}

_SYSTEM_VOLUME_DECREASE_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        rf"^(?:уменьши|убавь|сбавь|понизь)\s+(?:мне\s+)?громкост[ьи]{_DEVICE_FILLER_RU}"
        rf"\s+на\s+(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(rf"^(?:зменш\w*|знизь)\s+гучність{_DEVICE_FILLER_UK}\s+на\s+(\d+)(?:\s*відсотк\w*)?$"),
    "en": re.compile(rf"^(?:decrease|lower|turn\s+down)\s+volume{_DEVICE_FILLER_EN}\s+by\s+(\d+)(?:\s*percent)?$"),
}

_SYSTEM_VOLUME_SET_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        rf"^(?:(?:поставь|сделай|установи|переключи)\s+)?(?:мне\s+)?громкост[ьи]{_DEVICE_FILLER_RU}"
        rf"\s+(?:на\s+)?(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(
        rf"^(?:(?:постав|зроби|встанови)\s+)?гучність{_DEVICE_FILLER_UK}\s+(?:на\s+)?(\d+)"
        rf"(?:\s*відсотк\w*)?$"
    ),
    "en": re.compile(
        rf"^(?:set\s+)?(?:the\s+)?(?:system\s+)?volume{_DEVICE_FILLER_EN}(?:\s+to)?\s+(\d+)(?:\s*percent)?$"
    ),
}

_SYSTEM_BRIGHTNESS_SET_TO_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        r"^(?:(?:поставь|сделай|установи|переключи|увеличь|увеличи|уменьши|убавь|прибавь|подними|повысь|"
        rf"понизь|сбавь)\s+)?(?:мне\s+)?яркост[ьи]{_DEVICE_FILLER_RU}\s+до\s+(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(
        rf"^(?:(?:постав|зроби|встанови|збільш\w*|підніми|зменш\w*|знизь)\s+)?яскравіст[ьі]{_DEVICE_FILLER_UK}"
        rf"\s+до\s+(\d+)(?:\s*відсотк\w*)?$"
    ),
    "en": re.compile(
        rf"^(?:(?:set|increase|raise|decrease|lower|dim)\s+)?(?:the\s+)?(?:screen\s+|display\s+)?brightness"
        rf"{_DEVICE_FILLER_EN}\s+to\s+(\d+)(?:\s*percent)?$"
    ),
}

_SYSTEM_BRIGHTNESS_INCREASE_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        rf"^(?:увеличь|увеличи|прибавь|подними|повысь|добавь)\s+(?:мне\s+)?яркост[ьи]{_DEVICE_FILLER_RU}"
        rf"\s+на\s+(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(
        rf"^(?:збільш\w*|підніми|додай)\s+яскравіст[ьі]{_DEVICE_FILLER_UK}\s+на\s+(\d+)(?:\s*відсотк\w*)?$"
    ),
    "en": re.compile(
        rf"^(?:increase|raise|turn\s+up)\s+(?:the\s+)?(?:screen\s+|display\s+)?brightness{_DEVICE_FILLER_EN}"
        rf"\s+by\s+(\d+)(?:\s*percent)?$"
    ),
}

_SYSTEM_BRIGHTNESS_DECREASE_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        rf"^(?:уменьши|убавь|сбавь|понизь|снизь)\s+(?:мне\s+)?яркост[ьи]{_DEVICE_FILLER_RU}"
        rf"\s+на\s+(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(rf"^(?:зменш\w*|знизь)\s+яскравіст[ьі]{_DEVICE_FILLER_UK}\s+на\s+(\d+)(?:\s*відсотк\w*)?$"),
    "en": re.compile(
        rf"^(?:decrease|lower|dim|turn\s+down)\s+(?:the\s+)?(?:screen\s+|display\s+)?brightness"
        rf"{_DEVICE_FILLER_EN}\s+by\s+(\d+)(?:\s*percent)?$"
    ),
}

_SYSTEM_BRIGHTNESS_SET_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(
        rf"^(?:(?:поставь|сделай|установи|переключи)\s+)?(?:мне\s+)?яркост[ьи]{_DEVICE_FILLER_RU}"
        rf"\s+(?:на\s+)?(\d+)(?:\s*процент\w*)?$"
    ),
    "uk": re.compile(
        rf"^(?:(?:постав|зроби|встанови)\s+)?яскравіст[ьі]{_DEVICE_FILLER_UK}\s+(?:на\s+)?(\d+)"
        rf"(?:\s*відсотк\w*)?$"
    ),
    "en": re.compile(
        rf"^(?:set\s+)?(?:the\s+)?(?:screen\s+|display\s+)?brightness{_DEVICE_FILLER_EN}"
        rf"(?:\s+to)?\s+(\d+)(?:\s*percent)?$"
    ),
}


def _level_rules(
    set_command: str,
    change_command: str,
    *,
    set_to: Patterns,
    increase_by: Patterns,
    decrease_by: Patterns,
    set_level: Patterns,
) -> tuple[Rule, ...]:
    """ "Увеличь до 50" sets a level while "увеличь на 10" changes it, so the
    "до" patterns come before the increase/decrease ones."""
    return (
        pattern_rule(set_command, set_to, "percent"),
        pattern_rule(change_command, increase_by, "delta_percent"),
        pattern_rule(change_command, decrease_by, "delta_percent", prefix="-"),
        pattern_rule(set_command, set_level, "percent"),
    )


RULES: tuple[Rule, ...] = (
    *_level_rules(
        "set_assistant_volume",
        "change_assistant_volume",
        set_to=_ASSISTANT_VOLUME_SET_TO_PATTERNS,
        increase_by=_ASSISTANT_VOLUME_INCREASE_PATTERNS,
        decrease_by=_ASSISTANT_VOLUME_DECREASE_PATTERNS,
        set_level=_ASSISTANT_VOLUME_SET_PATTERNS,
    ),
    *_level_rules(
        "set_volume",
        "change_volume",
        set_to=_SYSTEM_VOLUME_SET_TO_PATTERNS,
        increase_by=_SYSTEM_VOLUME_INCREASE_PATTERNS,
        decrease_by=_SYSTEM_VOLUME_DECREASE_PATTERNS,
        set_level=_SYSTEM_VOLUME_SET_PATTERNS,
    ),
    *_level_rules(
        "set_brightness",
        "change_brightness",
        set_to=_SYSTEM_BRIGHTNESS_SET_TO_PATTERNS,
        increase_by=_SYSTEM_BRIGHTNESS_INCREASE_PATTERNS,
        decrease_by=_SYSTEM_BRIGHTNESS_DECREASE_PATTERNS,
        set_level=_SYSTEM_BRIGHTNESS_SET_PATTERNS,
    ),
)
"""The assistant's own volume comes first: "твою громкость" is the more
specific phrase."""
