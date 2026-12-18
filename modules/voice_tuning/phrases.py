from __future__ import annotations

TUNING_PHRASES: dict[str, tuple[str, ...]] = {
    "ru": (
        "Напомни в воскресенье полить цветы",
        "Убавь громкость",
        "Открой калькулятор",
        "Какая погода будет в пятницу",
        "Создай папку с проектами на рабочем столе",
        "Заблокируй экран",
        "Включи следующую песню",
        "Найди рецепт вишнёвого пирога",
        "Сколько осталось заряда батареи",
        "Сверни окно браузера",
        "Запусти секундомер",
        "Покажи мои ближайшие события",
    ),
    "uk": (
        "Нагадай у неділю полити квіти",
        "Зменш гучність",
        "Відкрий калькулятор",
        "Яка погода буде у п'ятницю",
        "Створи папку з проєктами на робочому столі",
        "Заблокуй екран",
        "Увімкни наступну пісню",
        "Знайди рецепт вишневого пирога",
        "Скільки залишилося заряду батареї",
        "Згорни вікно браузера",
        "Запусти секундомір",
        "Покажи мої найближчі події",
    ),
    "en": (
        "Remind me on Sunday to water the flowers",
        "Lower the volume",
        "Open the calculator",
        "What will the weather be like on Friday",
        "Create a projects folder on the desktop",
        "Lock the screen",
        "Play the next song",
        "Find a recipe for cherry pie",
        "How much battery is left",
        "Minimize the browser window",
        "Start the stopwatch",
        "Show my upcoming events",
    ),
}
"""Read aloud while tuning. None of them, nor a close variant, is in
COMMAND_HINTS: that would make the hint look better than it is. Numbers and
foreign names are left out, since they can rightly be written in many ways."""
