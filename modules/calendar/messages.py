from __future__ import annotations

from core.i18n import Message
from modules.calendar.domain import RecurrenceRule

RECURRENCE: dict[RecurrenceRule, Message] = {
    RecurrenceRule.NONE: Message("не повторяется", "не повторюється", "does not repeat"),
    RecurrenceRule.DAILY: Message("каждый день", "щодня", "every day"),
    RecurrenceRule.WEEKLY: Message("каждую неделю", "щотижня", "every week"),
    RecurrenceRule.MONTHLY: Message("каждый месяц", "щомісяця", "every month"),
    RecurrenceRule.YEARLY: Message("каждый год", "щороку", "every year"),
}
EVENT_ADDED = Message(
    "Событие «{title}» добавлено на {time}.", "Подію «{title}» додано на {time}.", "Event “{title}” added for {time}."
)
REPEATS = Message("Повтор: {rule}.", "Повтор: {rule}.", "Repeats {rule}.")
CRITICAL = Message("Критическое напоминание.", "Критичне нагадування.", "Critical reminder.")
UPCOMING = Message("Ближайшие события: {events}.", "Найближчі події: {events}.", "Upcoming events: {events}.")
NO_UPCOMING = Message("Ближайших событий нет.", "Найближчих подій немає.", "There are no upcoming events.")
NOTIFICATION_TITLE = Message("Напоминание", "Нагадування", "Reminder")
