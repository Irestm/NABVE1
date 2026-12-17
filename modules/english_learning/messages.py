from __future__ import annotations

from core.i18n import Message
from modules.english_learning.difficulty import Verdict

VERDICTS: dict[Verdict, Message] = {
    "Подходит": Message("Подходит", "Підходить", "Suits you"),
    "Подходит с усилием": Message("Подходит с усилием", "Підходить із зусиллям", "Suits you with effort"),
    "Пока рано": Message("Пока рано", "Поки зарано", "Too early"),
}
GENERAL_KNOWLEDGE_NOTE = Message(
    "Оценка по общим знаниям, без анализа субтитров — может быть неточной.",
    "Оцінка за загальними знаннями, без аналізу субтитрів — може бути неточною.",
    "An estimate from general knowledge, without subtitle analysis, so it may be inaccurate.",
)
LEVEL_NOT_UNDERSTOOD = Message(
    "Не понял уровень — укажите от A1 до C2.",
    "Не зрозумів рівень — вкажіть від A1 до C2.",
    "I didn't understand the level, give one from A1 to C2.",
)
LEVEL_SAVED = Message(
    "Запомнил: ваш уровень английского — **{level}**.",
    "Запам'ятав: ваш рівень англійської — **{level}**.",
    "Noted: your English level is **{level}**.",
)
WHICH_TITLE = Message(
    "О каком сериале или фильме речь? Напишите название.",
    "Про який серіал або фільм мова? Напишіть назву.",
    "Which series or film do you mean? Type the title.",
)
OFFER_ANALYSIS = Message(
    "«{title}» ещё нет в вашей библиотеке, поэтому честно посчитать сложность пока не по чему.\n\n"
    "Могу **проанализировать** субтитры (первую серию сериала или фильм целиком) — это как импорт, но без "
    "создания карточек. Учтите: скачивание тратит одну загрузку из дневного лимита OpenSubtitles.\n\n"
    "Или отвечу **по общим знаниям** — это будет менее точно.",
    "«{title}» ще немає у вашій бібліотеці, тому чесно порахувати складність поки немає за чим.\n\n"
    "Можу **проаналізувати** субтитри (першу серію серіалу або фільм цілком) — це як імпорт, лише без "
    "створення карток. Зважте: завантаження витрачає одну спробу з денного ліміту OpenSubtitles.\n\n"
    "Або відповім **за загальними знаннями** — це буде менш точно.",
    "“{title}” is not in your library yet, so there is nothing to measure its difficulty by.\n\n"
    "I can **analyze** the subtitles (the first episode of a series or the whole film). It works like an import, only "
    "without making cards. Note that it uses one download from the daily OpenSubtitles limit.\n\n"
    "Or I can answer **from general knowledge**, which is less accurate.",
)
NO_PROVIDER = Message(
    "Ни один ИИ-провайдер не ответил — проверьте раздел «Провайдеры ИИ».",
    "Жоден ШІ-провайдер не відповів — перевірте розділ «Провайдери ШІ».",
    "No AI provider answered, check the “AI providers” section.",
)
NO_ANSWER = Message(
    "Не удалось получить ответ ассистента.", "Не вдалося отримати відповідь асистента.", "Could not get an answer."
)
