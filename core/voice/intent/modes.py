from __future__ import annotations

from core.voice.intent.rules import Command, Rule, Utterance, contains_any, phrase_rule, says_any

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


def _start_board_game(utterance: Utterance) -> Command | None:
    if not says_any(utterance, _BOARD_GAME_PHRASES):
        return None
    for marker, game in _BOARD_GAME_KIND_MARKERS.get(utterance.language, {}).items():
        if marker in utterance.normalized:
            return Command(name="start_board_game", params={"game": game})
    return Command(name="start_board_game", params={"game": ""})


def _control_gestures(utterance: Utterance) -> Command | None:
    if not contains_any(utterance, _GESTURE_TRIGGER_WORDS):
        return None
    if contains_any(utterance, _GESTURE_CALIBRATE_MARKERS):
        return Command(name="gesture_calibrate", params={})
    if contains_any(utterance, _GESTURE_STOP_MARKERS):
        return Command(name="gesture_stop", params={})
    return Command(name="gesture_start", params={})


RULES: tuple[Rule, ...] = (
    _start_board_game,
    _control_gestures,
    phrase_rule("start_os_agent", _OS_AGENT_START_PHRASES),
    phrase_rule("start_discussion", _DISCUSSION_START_PHRASES),
    phrase_rule("fitness_activate_context", _FITNESS_START_PHRASES),
)
