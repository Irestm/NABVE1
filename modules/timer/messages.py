from __future__ import annotations

from core.i18n import Message

DEFAULT_LABEL = Message("Таймер", "Таймер", "Timer")
HOURS = Message("{count} ч", "{count} год", "{count} h")
MINUTES = Message("{count} мин", "{count} хв", "{count} min")
SECONDS = Message("{count} сек", "{count} сек", "{count} sec")
STARTED = Message(
    "«{label}» поставлен на {duration} — сообщу, когда время выйдет.",
    "«{label}» поставлено на {duration} — повідомлю, коли час вийде.",
    "“{label}” is set for {duration}. I'll tell you when the time is up.",
)
CANCELLED = Message("Таймер отменён.", "Таймер скасовано.", "Timer cancelled.")
NOT_FOUND = Message(
    "Таймер с таким номером не найден.", "Таймер із таким номером не знайдено.", "There is no timer with that number."
)
CANCELLED_COUNT = Message("Отменено таймеров: {count}.", "Скасовано таймерів: {count}.", "Timers cancelled: {count}.")
NONE_ACTIVE = Message("Активных таймеров нет.", "Активних таймерів немає.", "There are no active timers.")
REMAINING = Message("{label} — осталось {duration}", "{label} — залишилося {duration}", "{label}, {duration} left")
ACTIVE = Message("Активные таймеры: {timers}.", "Активні таймери: {timers}.", "Active timers: {timers}.")
STOPWATCH_STARTED = Message("Секундомер запущен.", "Секундомір запущено.", "Stopwatch started.")
STOPWATCH_RESULT = Message("Секундомер: {duration}.", "Секундомір: {duration}.", "Stopwatch: {duration}.")
TIME_IS_UP = Message("Время вышло.", "Час вийшов.", "Time is up.")
TIMER_FIRED = Message("{label}: время вышло.", "{label}: час вийшов.", "{label}: time is up.")
