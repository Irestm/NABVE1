from __future__ import annotations

from core.i18n import Message

WATCHING = Message(
    "Слежу за сообщениями от {contact}.", "Стежу за повідомленнями від {contact}.", "Watching messages from {contact}."
)
WATCHED = Message("Отслеживаю: {contacts}.", "Відстежую: {contacts}.", "Watching: {contacts}.")
NOBODY_WATCHED = Message(
    "Список отслеживаемых контактов пуст.", "Список відстежуваних контактів порожній.", "No contacts are being watched."
)
SENT = Message("Отправлено.", "Надіслано.", "Sent.")
SNOOZED = Message("Отложено на {minutes} мин.", "Відкладено на {minutes} хв.", "Snoozed for {minutes} min.")
NOTIFICATION_TITLE = Message("Сообщение от {sender}", "Повідомлення від {sender}", "Message from {sender}")
