from __future__ import annotations

from core.i18n import Message

ALL_DONE = Message("Готово, всё выполнено.", "Готово, усе виконано.", "Done, everything is completed.")
PARTLY_DONE = Message(
    "Не всё выполнилось: {reason}", "Не все виконалося: {reason}", "Not everything was completed: {reason}"
)
