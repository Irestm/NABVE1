from __future__ import annotations

from core.i18n import Message, Plural

NOT_CONFIGURED = Message(
    "Gmail не подключён. Настрой переменные окружения ASSISTANT_GMAIL_CLIENT_ID/"
    "ASSISTANT_GMAIL_CLIENT_SECRET и выполни один раз: python -m modules.gmail.login",
    "Gmail не підключено. Налаштуй змінні середовища ASSISTANT_GMAIL_CLIENT_ID/"
    "ASSISTANT_GMAIL_CLIENT_SECRET і виконай один раз: python -m modules.gmail.login",
    "Gmail is not connected. Set the environment variables ASSISTANT_GMAIL_CLIENT_ID/"
    "ASSISTANT_GMAIL_CLIENT_SECRET and run once: python -m modules.gmail.login",
)
UNAVAILABLE = Message(
    "Не удалось подключиться к Gmail, попробуй ещё раз чуть позже.",
    "Не вдалося підключитися до Gmail, спробуй ще раз трохи пізніше.",
    "Could not connect to Gmail, try again a little later.",
)
NOTHING_FOUND = Message("Писем не найдено.", "Листів не знайдено.", "No emails found.")
NO_SUBJECT = Message("без темы", "без теми", "no subject")
EMAIL_LINE = Message(
    "{index}. От {sender}: {subject} — {snippet}",
    "{index}. Від {sender}: {subject} — {snippet}",
    "{index}. From {sender}: {subject} — {snippet}",
)
FOUND = Message("Нашёл {count} {emails}.", "Знайшов {count} {emails}.", "Found {count} {emails}.")
EMAILS = Plural(("письмо", "письма", "писем"), ("лист", "листи", "листів"), ("email", "emails"))
EMAIL_HEADER = Message(
    "Письмо от {sender}, тема: {subject}.",
    "Лист від {sender}, тема: {subject}.",
    "Email from {sender}, subject: {subject}.",
)
ONLY_BEGINNING = Message(
    "Письмо длинное, прочитал начало.",
    "Лист довгий, прочитав початок.",
    "The email is long, so I read only the beginning.",
)
WHAT_TO_SEARCH = Message(
    "Не понял, что искать в почте.",
    "Не зрозумів, що шукати в пошті.",
    "I didn't understand what to look for in your mail.",
)
NO_MATCH = Message("Подходящее письмо не найдено.", "Відповідний лист не знайдено.", "No matching email found.")
UNKNOWN_ACTION = Message("Неизвестное действие с почтой.", "Невідома дія з поштою.", "Unknown mail action.")
NOT_UNDERSTOOD = Message(
    "Не понял, что нужно сделать с почтой.",
    "Не зрозумів, що потрібно зробити з поштою.",
    "I didn't understand what to do with your mail.",
)
