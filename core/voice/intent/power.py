from __future__ import annotations

from difflib import SequenceMatcher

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
        "заблокируй комп",
        "заблокируй ноутбук",
        "заблокируй ноут",
        "заблокировать экран",
        "заблокировать компьютер",
        "блокируй экран",
    },
    "uk": {
        "заблокуй комп'ютер",
        "заблокуй пк",
        "заблокуй екран",
        "блокування екрана",
        "заблокуй ноутбук",
        "заблокувати екран",
    },
    "en": {
        "lock screen",
        "lock my screen",
        "lock the workstation",
        "lock the session",
        "lock the screen",
        "lock the computer",
        "lock my computer",
        "lock the pc",
        "lock computer",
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
        "усыпи компьютер",
        "усыпи ноутбук",
        "включи спящий режим",
        "перейди в спящий режим",
        "переведи компьютер в спящий режим",
        "переведи ноутбук в спящий режим",
        "спящий режим компьютера",
    },
    "uk": {
        "режим сну",
        "сплячий режим",
        "переведи в сплячий режим",
        "увімкни сплячий режим",
        "переведи комп'ютер в сплячий режим",
        "приспати",
        "приспи комп'ютер",
    },
    "en": {
        "go to sleep",
        "sleep mode",
        "suspend to ram",
        "suspend",
        "suspend the computer",
        "put the computer to sleep",
        "put my computer to sleep",
        "put the pc to sleep",
        "enable sleep mode",
    },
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
        "выключи комп",
        "выключи пк",
        "выключи ноутбук",
        "выключи ноут",
        "выключи систему",
        "выключай компьютер",
        "выключить компьютер",
        "выруби компьютер",
        "вырубай компьютер",
        "отруби компьютер",
        "отрубай компьютер",
        "заверши работу компьютера",
    },
    "uk": {
        "вимкни комп'ютер",
        "вимкни комп",
        "вимкни пк",
        "вимкни ноутбук",
        "вимикай комп'ютер",
        "вимкнути комп'ютер",
        "вируби комп'ютер",
    },
    "en": {
        "shut down",
        "shutdown",
        "shut down the computer",
        "shut down my computer",
        "shut down the pc",
        "shut the computer down",
        "turn off the computer",
        "turn off my computer",
        "turn the computer off",
        "power off the computer",
    },
}

_RESTART_PHRASES: dict[str, set[str]] = {
    "ru": {
        "перезагрузи компьютер",
        "перезагрузи комп",
        "перезагрузи пк",
        "перезагрузи ноутбук",
        "перезагрузи систему",
        "перезапусти компьютер",
        "ребутни компьютер",
        "перезагрузить компьютер",
    },
    "uk": {"перезавантаж комп'ютер", "перезавантаж комп", "перезавантаж пк", "перезавантаж ноутбук"},
    "en": {
        "restart",
        "reboot",
        "restart the computer",
        "restart my computer",
        "restart the pc",
        "reboot the computer",
        "reboot my computer",
    },
}

_POWER_FILLER_WORDS: dict[str, frozenset[str]] = {
    "ru": frozenset({"пожалуйста", "давай", "сейчас", "срочно", "уже", "ну", "ка", "джарвис", "ассистент", "набве"}),
    "uk": frozenset({"будь", "ласка", "давай", "зараз", "терміново", "вже", "ну", "джарвіс", "асистент"}),
    "en": frozenset({"please", "now", "right", "just", "jarvis", "assistant"}),
}

_MISHEARD_WORD_MIN_LENGTH = 6
_MISHEARD_WORD_SIMILARITY = 0.85


def _same_word(heard: str, expected: str) -> bool:
    if heard == expected:
        return True
    if min(len(heard), len(expected)) < _MISHEARD_WORD_MIN_LENGTH:
        return False
    return SequenceMatcher(None, heard, expected).ratio() >= _MISHEARD_WORD_SIMILARITY


def _same_phrase(heard: list[str], expected: str) -> bool:
    words = expected.split()
    if len(heard) != len(words) or heard[0] != words[0]:
        return False
    return all(_same_word(h, e) for h, e in zip(heard[1:], words[1:], strict=True))


def _whole_phrase_rule(command_name: str, phrases: dict[str, set[str]]) -> Rule:
    """Shutting down, sleeping or locking the computer by mistake is too
    costly to guess at, so unlike the fuzzy rules the whole utterance has to be one of the phrases,
    give or take a few filler words and a slightly misheard long word after
    the verb ("выключи компьютир"); the verb itself must be exact, since
    "включи" and "выключи" differ by two letters. "выключи звук", "включи компьютер",
    "не выключай компьютер", "как выключить компьютер" or "shut down chrome"
    are then not this command, and "открой браузер и выключи компьютер" is
    left to the multi-command splitter instead of swallowing the first part."""

    def rule(utterance: Utterance) -> Command | None:
        fillers = _POWER_FILLER_WORDS.get(utterance.language, frozenset())
        core = [word for word in utterance.normalized.split() if word not in fillers]
        if not core or not any(_same_phrase(core, phrase) for phrase in phrases.get(utterance.language, set())):
            return None
        return Command(name=command_name, params={})

    return rule


def _set_power_profile(utterance: Utterance) -> Command | None:
    for phrase, mode in _POWER_PROFILE_PHRASES.get(utterance.language, {}).items():
        if fuzzy_contains_phrase(utterance.normalized, phrase):
            return Command(name="set_power_profile", params={"mode": mode})
    return None


RULES: tuple[Rule, ...] = (
    _whole_phrase_rule("lock_screen", _LOCK_SCREEN_PHRASES),
    _whole_phrase_rule("suspend", _SUSPEND_PHRASES),
    phrase_rule("get_power_profile", _POWER_PROFILE_GET_PHRASES),
    _set_power_profile,
    _whole_phrase_rule("shutdown", _SHUTDOWN_PHRASES),
    _whole_phrase_rule("restart", _RESTART_PHRASES),
)
