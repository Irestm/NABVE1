from __future__ import annotations

from core.i18n import Message, t
from modules.delayed_execution.command_parser import DelaySpec

_ONE_HOUR = Message("час", "годину", "an hour")
_HOURS = Message("{count} ч", "{count} год", "{count} h")
_MINUTES = Message("{count} мин", "{count} хв", "{count} min")
_SECONDS = Message("{count} с", "{count} с", "{count} s")
_HOURS_MINUTES = Message("{hours} ч {minutes} мин", "{hours} год {minutes} хв", "{hours} h {minutes} min")

_IN = Message("через {duration}", "через {duration}", "in {duration}")
_AT = Message("в {time}", "о {time}", "at {time}")
_ON = Message("{date} в {time}", "{date} о {time}", "on {date} at {time}")
_FOR = Message("на {duration}", "на {duration}", "by {duration}")
_UNTIL = Message("на {time}", "на {time}", "until {time}")
_UNTIL_DATE = Message("на {date}, {time}", "на {date}, {time}", "until {date}, {time}")

SCHEDULED = Message("Хорошо, «{command}» — {when}.", "Добре, «{command}» — {when}.", "Okay, “{command}” {when}.")
CONFIRM_DANGEROUS = Message(
    "Отложить «{command}» {when}? Это действие требует подтверждения.",
    "Відкласти «{command}» {when}? Ця дія потребує підтвердження.",
    "Postpone “{command}” {when}? This action needs confirmation.",
)
CONFIRM_HEARD_REMINDER = Message(
    "Напомнить {when}: «{title}»?", "Нагадати {when}: «{title}»?", "Remind you {when}: “{title}”?"
)
NOT_REMINDING = Message(
    "Хорошо, напоминание не создаю.", "Добре, нагадування не створюю.", "Okay, no reminder created."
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
UNCLEAR_TIME = Message(
    "Не понял, когда выполнить: «{marker}». Скажите, например, «через 10 минут» или «в 18:30».",
    "Не зрозумів, коли виконати: «{marker}». Скажіть, наприклад, «через 10 хвилин» або «о 18:30».",
    "I didn't understand when to do it: “{marker}”. Say, for example, “in 10 minutes” or “at 6:30 pm”.",
)
CANNOT_POSTPONE = Message(
    "«{command}» нельзя отложить — скажите это, когда нужно выполнить.",
    "«{command}» не можна відкласти — скажіть це, коли треба виконати.",
    "“{command}” can't be postponed — say it when it should be done.",
)
UNKNOWN_COMMAND = Message(
    "Не могу отложить «{command}»: такой команды нет.",
    "Не можу відкласти «{command}»: такої команди немає.",
    "I can't postpone “{command}”: there is no such command.",
)
MEDIA_NEEDS_QUERY = Message(
    "Не понял, что именно включить позже: назовите, например, «включи музыку queen через 10 минут».",
    "Не зрозумів, що саме увімкнути пізніше: назвіть, наприклад, «увімкни музику queen через 10 хвилин».",
    "I didn't catch what to play later: name it, for example, “play music queen in 10 minutes”.",
)
REMINDER_DATE_UNCLEAR = Message(
    "Не понял дату напоминания «{command}». Скажите, например, «напомни мне завтра в 9 утра позвонить маме».",
    "Не зрозумів дату нагадування «{command}». Скажіть, наприклад, «нагадай мені завтра о 9 ранку подзвонити мамі».",
    "I didn't understand the date of the reminder “{command}”. Say, for example, “remind me tomorrow at 9 am to call mom”.",
)
NOTIFICATION_TITLE = Message("Отложенная задача", "Відкладене завдання", "Scheduled task")
TASK_DONE = Message(
    "Отложенная задача «{text}» выполнена.",
    "Відкладене завдання «{text}» виконано.",
    "The scheduled task “{text}” is done.",
)
TASK_FAILED = Message(
    "Не удалось выполнить отложенную задачу «{text}».",
    "Не вдалося виконати відкладене завдання «{text}».",
    "The scheduled task “{text}” failed.",
)
TASK_SKIPPED = Message(
    "Отложенная задача «{text}» пропущена: её время прошло, пока ассистент не работал.",
    "Відкладене завдання «{text}» пропущено: його час минув, поки асистент не працював.",
    "The scheduled task “{text}” was skipped: its time passed while the assistant was not running.",
)
REMINDER_DEFAULT_TITLE = Message("Напоминание", "Нагадування", "Reminder")
NO_TASKS = Message("Отложенных задач нет.", "Відкладених завдань немає.", "There are no scheduled tasks.")
TASK_LINE = Message("№{number}: {text} — в {time}", "№{number}: {text} — о {time}", "No. {number}: {text} at {time}")
TASK_LINE_DATED = Message(
    "№{number}: {text} — {date} в {time}",
    "№{number}: {text} — {date} о {time}",
    "No. {number}: {text} on {date} at {time}",
)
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
    if seconds > 3600 and seconds % 60 == 0:
        return t(_HOURS_MINUTES, language, hours=seconds // 3600, minutes=seconds % 3600 // 60)
    if seconds % 60 == 0:
        return t(_MINUTES, language, count=seconds // 60)
    return t(_SECONDS, language, count=seconds)


def when_text(delay: DelaySpec, language: str | None = None) -> str:
    """ "через 10 мин" for a relative delay, "в 18:30" for a clock time."""
    if delay.dated:
        return t(_ON, language, date=delay.run_at.strftime("%d.%m.%Y"), time=delay.run_at.strftime("%H:%M"))
    if delay.seconds is None:
        return t(_AT, language, time=delay.run_at.strftime("%H:%M"))
    return t(_IN, language, duration=_duration(delay.seconds, language))


def postpone_text(delay: DelaySpec, language: str | None = None) -> str:
    """ "на 10 мин" or "на 18:30", to follow "отложить"."""
    if delay.dated:
        return t(_UNTIL_DATE, language, date=delay.run_at.strftime("%d.%m.%Y"), time=delay.run_at.strftime("%H:%M"))
    if delay.seconds is None:
        return t(_UNTIL, language, time=delay.run_at.strftime("%H:%M"))
    return t(_FOR, language, duration=_duration(delay.seconds, language))
