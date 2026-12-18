from __future__ import annotations

from core.voice.intent.rules import normalize
from core.voice.phrase_matching import fuzzy_matches_any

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

RESIGN_PHRASES: dict[str, set[str]] = {
    "ru": {"сдаюсь", "я сдаюсь", "сдаться", "хочу сдаться"},
    "uk": {"здаюся", "я здаюся", "здатися"},
    "en": {"i resign", "i give up", "resign"},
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


def is_stop_command(text: str, language: str) -> bool:
    """Fuzzy, not exact set membership: stopping is harmless, missing a stop
    is not. This used to be the one holdout still doing a byte-for-byte
    comparison of the *entire* normalized utterance against STOP_PHRASES,
    which meant barge-in (see core/voice/barge_in.py's 1.2s rolling window)
    failed to recognize the stop word whenever the window also captured so
    much as one extra stray word alongside it (background noise, the tail
    of the assistant's own speech bleeding into the mic, ...) - a single
    word buried in a two-word transcription could never equal a one-word
    set member."""
    normalized = normalize(text)
    if not normalized:
        return False
    return fuzzy_matches_any(normalized, STOP_PHRASES.get(language, set()))


def is_resign_command(text: str, language: str) -> bool:
    normalized = normalize(text)
    if not normalized:
        return False
    return fuzzy_matches_any(normalized, RESIGN_PHRASES.get(language, set()))


def is_fitness_exit_command(text: str, language: str) -> bool:
    normalized = normalize(text)
    if not normalized:
        return False
    return fuzzy_matches_any(normalized, _FITNESS_EXIT_PHRASES.get(language, set()))


_AGREEING_NEGATIONS: dict[str, set[str]] = {
    "ru": {"не вопрос", "не против", "не возражаю", "без проблем", "почему бы и нет", "почему нет"},
    "uk": {"не питання", "не проти", "не заперечую", "без проблем", "чому б і ні", "чому ні"},
    "en": {"no problem", "no problem at all", "why not", "not a problem", "no worries"},
}

_NEGATION_WORDS: frozenset[str] = frozenset(
    {
        "не",
        "нет",
        "неа",
        "ни",
        "никогда",
        "ні",
        "ніколи",
        "no",
        "not",
        "nope",
        "nah",
        "never",
        "don't",
        "dont",
        "won't",
        "can't",
        "shouldn't",
    }
)

_HESITATION_PHRASES: dict[str, set[str]] = {
    "ru": {
        "подумать",
        "подумаю",
        "подумай",
        "может",
        "может быть",
        "наверное",
        "потом",
        "позже",
        "попозже",
        "отменим",
        "отменяй",
        "передумал",
        "передумала",
        "не знаю",
        "сомневаюсь",
        "назад",
    },
    "uk": {
        "подумати",
        "подумаю",
        "можливо",
        "може",
        "мабуть",
        "потім",
        "пізніше",
        "скасовуй",
        "передумав",
        "передумала",
        "не знаю",
        "назад",
    },
    "en": {"maybe", "perhaps", "later", "not sure", "go back", "hold on", "let me think", "undo"},
}


def _contains_phrase(padded: str, phrases: set[str]) -> bool:
    return any(f" {phrase} " in padded for phrase in phrases)


def _padded(text: str) -> str:
    return f" {' '.join(normalize(text).split())} "


def _all_languages(table: dict[str, set[str]]) -> set[str]:
    return set().union(*table.values())


def is_affirmative(text: str, language: str) -> bool:
    """Exact words and phrases on word boundaries, never fuzzy: this gates
    shutting the computer down and deleting files, and fuzzy matching took
    "два" or "еда" for "да". Any refusal, negation or hesitation in the
    reply wins ("да нет", "absolutely not", "давай потом"), except for set
    phrases that agree through a negation ("не вопрос", "why not"). Saying
    "да ладно" in disbelief still counts as yes: that is the accepted cost."""
    padded = _padded(text)
    if not padded.strip():
        return False
    agreeing = _all_languages(_AGREEING_NEGATIONS)
    if _contains_phrase(padded, agreeing):
        for phrase in agreeing:
            padded = padded.replace(f" {phrase} ", " ")
        if not padded.strip():
            return True
        return not is_negative(padded, language)
    if is_negative(padded, language):
        return False
    return _contains_phrase(padded, AFFIRMATIVE_PHRASES.get(language, set()) | AFFIRMATIVE_PHRASES["ru"])


def is_negative(text: str, language: str) -> bool:
    """Exact word boundaries, never fuzzy: short words like "нет"/"не" sit
    too close to common noise transcriptions. Refusals, negations and
    hesitations of every language count, since the reply language is a guess."""
    padded = _padded(text)
    if any(word in _NEGATION_WORDS for word in padded.split()):
        return True
    return _contains_phrase(padded, _all_languages(NEGATIVE_PHRASES) | _all_languages(_HESITATION_PHRASES))
