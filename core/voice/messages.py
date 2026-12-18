from __future__ import annotations

from core.i18n import Message
from core.models import CommandStatus

STATUS_REPLIES: dict[CommandStatus, Message] = {
    CommandStatus.EXECUTED: Message("Готово.", "Готово.", "Done."),
    CommandStatus.CONFIRMATION_REQUIRED: Message(
        "Требуется подтверждение. Скажите «да», чтобы продолжить.",
        "Потрібне підтвердження. Скажіть «так», щоб продовжити.",
        "Confirmation required. Say 'yes' to proceed.",
    ),
    CommandStatus.CANCELLED: Message("Отменено.", "Скасовано.", "Cancelled."),
    CommandStatus.FAILED: Message(
        "Не удалось выполнить команду.", "Не вдалося виконати команду.", "The command could not be executed."
    ),
}
NOT_UNDERSTOOD_MALE = Message("Не понял команду.", "Не зрозумів команду.", "I didn't understand that command.")
NOT_UNDERSTOOD_FEMALE = Message("Не поняла команду.", "Не зрозуміла команду.", "I didn't understand that command.")
TRAY_HIDE = Message("Хорошо, ухожу в фон.", "Добре, йду у фон.", "Okay, going to the background.")
TRAY_SHOW = Message("Возвращаюсь.", "Повертаюся.", "Coming back.")

REMINDER = Message("Напоминание: {title}", "Нагадування: {title}", "Reminder: {title}")
CRITICAL_REMINDER = Message("У вас запланировано: {title}", "У вас заплановано: {title}", "You have planned: {title}")
CRITICAL_ACK_REQUEST = Message(
    "Скажите «понял», чтобы продолжить.",
    "Скажіть «зрозуміло», щоб продовжити.",
    "Say 'got it' to continue.",
)
CRITICAL_ACK_ACCEPTED = Message("Принято.", "Прийнято.", "Noted.")

WHAT_WITH_CODE = Message(
    "Что именно сделать с кодом?", "Що саме зробити з кодом?", "What exactly should I do with the code?"
)
DID_YOU_MEAN_APP = Message("Вы имели в виду {name}?", "Ви мали на увазі {name}?", "Did you mean {name}?")
WHAT_MOOD = Message("Какое у вас сегодня настроение?", "Який у вас сьогодні настрій?", "What mood are you in today?")

NO_PENDING_MESSAGES = Message("Нет ожидающих сообщений.", "Немає повідомлень в очікуванні.", "No pending messages.")
FROM_WHOM = Message("От кого — {names}?", "Від кого — {names}?", "From whom — {names}?")
WHAT_TO_REPLY = Message("Что ответить?", "Що відповісти?", "What should I reply?")
SEND_REPLY = Message("{sender}: «{text}». Отправить?", "{sender}: «{text}». Надіслати?", "{sender}: “{text}”. Send it?")
NOT_SENDING = Message("Хорошо, не отправляю.", "Добре, не надсилаю.", "Okay, not sending.")
SNOOZE_FOR_HOW_LONG = Message("На сколько отложить?", "На скільки відкласти?", "Snooze for how long?")
WHICH_INSTRUCTION = Message("Какую инструкцию дать?", "Яку інструкцію дати?", "What instruction should I apply?")

NO_EXPLANATION = Message(
    "Не получилось сформулировать объяснение.",
    "Не вдалося сформулювати пояснення.",
    "I couldn't put an explanation together.",
)
WHAT_AND_WHEN = Message(
    "Что и на какое время записать?", "Що і на який час записати?", "What should I add, and for what time?"
)
RUN_CUSTOM_COMMAND = Message("Выполнить «{phrase}»?", "Виконати «{phrase}»?", "Run “{phrase}”?")
DID_YOU_MEAN_COMMAND = Message("Вы имели в виду: {action}?", "Ви мали на увазі: {action}?", "Did you mean: {action}?")
NOT_RUNNING = Message("Хорошо, не выполняю.", "Добре, не виконую.", "Okay, not running it.")
PART_NOT_UNDERSTOOD = Message(
    "Часть «{text}» не понял.", "Частину «{text}» не зрозумів.", "I didn't understand the part “{text}”."
)

DISCUSSION_OPENER = Message(
    "Слушаю вашу беседу. Скажите «что думаешь» с моим именем, чтобы спросить моё мнение, "
    "и «выйди из режима дискуссии» или кнопку «Закончить дискуссию», чтобы закончить.",
    "Слухаю вашу розмову. Скажіть «що думаєш» з моїм іменем, щоб спитати мою думку, "
    "і «вийди з режиму дискусії» або натисніть кнопку «Закончить дискуссию», щоб закінчити.",
    "I'm listening to your conversation. Say “what do you think” with my name to ask for my opinion, "
    "and “leave discussion mode” or press the «Закончить дискуссию» button to finish.",
)
DISCUSSION_LEAVING = Message("Выхожу из режима дискуссии.", "Виходжу з режиму дискусії.", "Leaving discussion mode.")

CUSTOM_COMMAND_NEEDS_DESKTOP = Message(
    "Команда «{phrase}» требует подтверждения — выполните её через голосового ассистента на компьютере.",
    "Команда «{phrase}» потребує підтвердження — виконайте її через голосового асистента на комп'ютері.",
    "The command “{phrase}” needs confirmation — run it through the voice assistant on the computer.",
)
BOARD_GAMES_NEED_DESKTOP = Message(
    "Играть в шахматы или шашки можно только через голосового ассистента на компьютере.",
    "Грати в шахи або шашки можна лише через голосового асистента на комп'ютері.",
    "You can play chess or checkers only through the voice assistant on the computer.",
)
AGENT_NEEDS_DESKTOP = Message(
    "Режим агента доступен только через голосового ассистента на компьютере.",
    "Режим агента доступний лише через голосового асистента на комп'ютері.",
    "Agent mode is available only through the voice assistant on the computer.",
)
MESSAGING_NEEDS_DESKTOP = Message(
    "Ответить или отложить сообщение можно только через голосового ассистента на компьютере, не отсюда.",
    "Відповісти або відкласти повідомлення можна лише через голосового асистента на комп'ютері, не звідси.",
    "You can reply to or snooze a message only through the voice assistant on the computer, not from here.",
)
PARTS_NOT_UNDERSTOOD = Message("не понял: {parts}", "не зрозумів: {parts}", "I didn't understand: {parts}")
PARTS_NEED_CONFIRMATION = Message(
    "требуют отдельного подтверждения: {parts}",
    "потребують окремого підтвердження: {parts}",
    "these need separate confirmation: {parts}",
)
