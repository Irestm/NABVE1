from __future__ import annotations

from core.voice.intent.rules import Command, Rule, Utterance, phrase_rule
from core.voice.phrase_matching import fuzzy_contains_phrase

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

_POWER_PROFILE_GET_PHRASES: dict[str, set[str]] = {
    "ru": {"какой режим питания", "какой профиль питания", "какой сейчас режим питания"},
    "uk": {"який режим живлення"},
    "en": {"what power profile", "which power mode"},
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


def _set_power_profile(utterance: Utterance) -> Command | None:
    for phrase, mode in _POWER_PROFILE_PHRASES.get(utterance.language, {}).items():
        if fuzzy_contains_phrase(utterance.normalized, phrase):
            return Command(name="set_power_profile", params={"mode": mode})
    return None


RULES: tuple[Rule, ...] = (
    phrase_rule("lock_screen", _LOCK_SCREEN_PHRASES),
    phrase_rule("suspend", _SUSPEND_PHRASES),
    phrase_rule("get_power_profile", _POWER_PROFILE_GET_PHRASES),
    _set_power_profile,
    phrase_rule("shutdown", _SHUTDOWN_PHRASES),
    phrase_rule("restart", _RESTART_PHRASES),
)
