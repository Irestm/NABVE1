from __future__ import annotations

from core.i18n import Message, t
from modules.delayed_execution.command_parser import DelaySpec

_ONE_HOUR = Message("час", "годину", "an hour")
_HOURS = Message("{count} ч", "{count} год", "{count} h")
_MINUTES = Message("{count} мин", "{count} хв", "{count} min")
_SECONDS = Message("{count} с", "{count} с", "{count} s")

_IN = Message("через {duration}", "через {duration}", "in {duration}")
_AT = Message("в {time}", "о {time}", "at {time}")
_FOR = Message("на {duration}", "на {duration}", "by {duration}")
_UNTIL = Message("на {time}", "на {time}", "until {time}")

SCHEDULED = Message("Хорошо, «{command}» — {when}.", "Добре, «{command}» — {when}.", "Okay, “{command}” {when}.")
CONFIRM_DANGEROUS = Message(
    "Отложить «{command}» {when}? Это действие требует подтверждения.",
    "Відкласти «{command}» {when}? Ця дія потребує підтвердження.",
    "Postpone “{command}” {when}? This action needs confirmation.",
)
NOT_POSTPONING = Message("Хорошо, не откладываю.", "Добре, не відкладаю.", "Okay, not postponing it.")
NOT_UNDERSTOOD = Message(
    "Не понял, что именно отложить: «{command}».",
    "Не зрозумів, що саме відкласти: «{command}».",
    "I didn't understand what to postpone: “{command}”.",
)
DANGEROUS_NEEDS_DESKTOP = Message(
    "«{command}» требует подтверждения — отложить это можно только через голосового ассистента на компьютере.",
    "«{command}» потребує підтвердження — відкласти це можна лише через голосового асистента на комп'ютері.",
    "“{command}” needs confirmation — it can be postponed only through the voice assistant on the computer.",
)
NO_TASKS = Message("Отложенных задач нет.", "Відкладених завдань немає.", "There are no scheduled tasks.")
TASK_LINE = Message("№{number}: {text} — в {time}", "№{number}: {text} — о {time}", "No. {number}: {text} at {time}")
TASKS = Message("Отложенные задачи: {tasks}.", "Відкладені завдання: {tasks}.", "Scheduled tasks: {tasks}.")
TASK_CANCELLED = Message(
    "Отложенная задача №{number} отменена.",
    "Відкладене завдання №{number} скасовано.",
    "Scheduled task No. {number} cancelled.",
)


def _duration(seconds: int, language: str | None) -> str:
    if seconds == 3600:
        return t(_ONE_HOUR, language)
    if seconds % 3600 == 0:
        return t(_HOURS, language, count=seconds // 3600)
    if seconds % 60 == 0:
        return t(_MINUTES, language, count=seconds // 60)
    return t(_SECONDS, language, count=seconds)


def when_text(delay: DelaySpec, language: str | None = None) -> str:
    """ "через 10 мин" for a relative delay, "в 18:30" for a clock time."""
    if delay.seconds is None:
        return t(_AT, language, time=delay.run_at.strftime("%H:%M"))
    return t(_IN, language, duration=_duration(delay.seconds, language))


def postpone_text(delay: DelaySpec, language: str | None = None) -> str:
    """ "на 10 мин" or "на 18:30", to follow "отложить"."""
    if delay.seconds is None:
        return t(_UNTIL, language, time=delay.run_at.strftime("%H:%M"))
    return t(_FOR, language, duration=_duration(delay.seconds, language))
