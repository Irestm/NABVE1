from __future__ import annotations

from core.i18n import Message

SET_NOT_FOUND = Message("Набор не найден", "Набір не знайдено", "Set not found")
CARD_NOT_FOUND = Message("Слово не найдено", "Слово не знайдено", "Word not found")
NO_GAME = Message("Сейчас нет активной тренировки", "Зараз немає активного тренування", "No study session is running")
NO_PAUSED = Message(
    "Сохранённой тренировки для этого набора нет",
    "Збереженого тренування для цього набору немає",
    "This set has no saved session",
)
STALE_GAME = Message(
    "Тренировка уже ушла дальше — обновите экран",
    "Тренування вже пішло далі — оновіть екран",
    "The session has moved on, refresh the screen",
)
WRONG_ACTION = Message(
    "Сейчас это действие недоступно", "Зараз ця дія недоступна", "This action is not available right now"
)
TITLE_REQUIRED = Message("Введите название набора", "Введіть назву набору", "Enter a set title")
NO_PAIRS = Message(
    "Не нашёл ни одной пары «термин - определение»",
    "Не знайшов жодної пари «термін - визначення»",
    "No “term - definition” pairs found",
)
NO_BLOCKS = Message(
    "Не нашёл ни одного блока «НАБОР: название» с парами «слово - перевод»",
    "Не знайшов жодного блоку «НАБІР: назва» з парами «слово - переклад»",
    "No titled set blocks with “word - translation” pairs found",
)
TOO_MANY_SETS = Message(
    "Можно иметь до {limit} наборов — удалите лишние",
    "Можна мати до {limit} наборів — видаліть зайві",
    "You can have up to {limit} sets, delete some first",
)
TOO_MANY_TERMS = Message(
    "Вместе слов: {count} — это больше лимита {limit}",
    "Разом слів: {count} — це більше за ліміт {limit}",
    "Together that is {count} words, over the limit of {limit}",
)
MERGE_MINIMUM = Message("Выберите хотя бы два набора", "Оберіть щонайменше два набори", "Choose at least two sets")
NO_WORDS_YET = Message("Сначала добавьте слова", "Спершу додайте слова", "Add some words first")
NO_CARDS = Message("В наборе нет слов", "У наборі немає слів", "The set has no words")
TWO_TERMS_NEEDED = Message(
    "Для подбора нужно хотя бы 2 термина",
    "Для підбору потрібно хоча б 2 терміни",
    "Matching needs at least 2 terms",
)
TWO_TRANSLATIONS_NEEDED = Message(
    "Для повторения с вариантами нужно хотя бы 2 разных перевода",
    "Для повторення з варіантами потрібно хоча б 2 різні переклади",
    "Reviewing with options needs at least 2 different translations",
)
NO_PROBLEM_WORDS = Message(
    "Проблемных слов в этой тренировке нет",
    "Проблемних слів у цьому тренуванні немає",
    "This session has no problem words",
)
SPEECH_FAILED = Message(
    "Не удалось озвучить — попробуйте позже",
    "Не вдалося озвучити — спробуйте пізніше",
    "Could not read it aloud, try again later",
)
UNKNOWN_LANGUAGE = Message("Неизвестный язык озвучки", "Невідома мова озвучки", "Unknown voice language")
PROBLEM_TITLE = Message("Проблемные слова", "Проблемні слова", "Problem words")
GENERAL_TITLE = Message("Общее тестирование", "Загальне тестування", "General test")
