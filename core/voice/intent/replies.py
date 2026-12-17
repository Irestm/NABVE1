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
    """Fuzzy, not exact set membership — same reasoning as is_affirmative
    below. This used to be the one holdout still doing a byte-for-byte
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


def is_affirmative(text: str, language: str) -> bool:
    """Fuzzy, not exact set membership — this gates real actions
    (dangerous-command confirmation, "did you mean X?" resolution), so a
    confirmation shouldn't silently fail just because the user said "да,
    давай" or "ну да" instead of a byte-for-byte "да". Known trade-off: an
    idiom where an affirmative word doesn't mean agreement ("да ладно" as
    disbelief, not "yes") could misfire — accepted because the reported,
    everyday failure mode was the opposite (a clear yes not being
    recognized), not a false confirmation."""
    normalized = normalize(text)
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
    normalized = f" {' '.join(normalize(text).split())} "
    phrases = NEGATIVE_PHRASES.get(language, set()) | NEGATIVE_PHRASES["ru"]
    return any(f" {phrase} " in normalized for phrase in phrases)
