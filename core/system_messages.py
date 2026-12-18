from __future__ import annotations

from core.i18n import Message

SCREEN_LOCKED = Message("Экран заблокирован.", "Екран заблоковано.", "The screen is locked.")
POWER_APP_REFUSED = Message(
    "Это команда выключения или перезагрузки — скажите «выключи компьютер» или «перезагрузи компьютер».",
    "Це команда вимкнення або перезавантаження — скажіть «вимкни комп'ютер» або «перезавантаж комп'ютер».",
    'That is a shutdown or restart command — say "shut down the computer" or "restart the computer".',
)
APP_NOT_OPENED = Message(
    "Не удалось открыть «{target}».", "Не вдалося відкрити «{target}».", "Could not open “{target}”."
)
APP_NOT_RUNNING = Message(
    "Не нашлось открытого приложения «{target}».",
    "Не знайшлося відкритої програми «{target}».",
    "No open app matches “{target}”.",
)
WINDOW_NOT_FOUND = Message("Не нашлось окна «{name}».", "Не знайшлося вікна «{name}».", "No window matches “{name}”.")
NO_ACTIVE_WINDOW = Message("Нет активного окна.", "Немає активного вікна.", "There is no active window.")
SUSPENDING = Message(
    "Перевожу компьютер в спящий режим.", "Переводжу комп'ютер у режим сну.", "Putting the computer to sleep."
)
POWER_PROFILES: dict[str, Message] = {
    "power-saver": Message("экономия энергии", "економія енергії", "power saver"),
    "balanced": Message("сбалансированный", "збалансований", "balanced"),
    "performance": Message("производительность", "продуктивність", "performance"),
}
POWER_PROFILE_SET = Message("Профиль питания: {profile}.", "Профіль живлення: {profile}.", "Power profile: {profile}.")
POWER_PROFILE_CURRENT = Message(
    "Текущий профиль питания: {profile}.",
    "Поточний профіль живлення: {profile}.",
    "The current power profile is {profile}.",
)
VOLUME_SET = Message(
    "Громкость установлена на {percent} процентов.",
    "Гучність встановлено на {percent} відсотків.",
    "Volume set to {percent} percent.",
)
VOLUME_CHANGED = Message(
    "Громкость: {percent} процентов.", "Гучність: {percent} відсотків.", "Volume: {percent} percent."
)
VOLUME_CURRENT = Message(
    "Текущая громкость: {percent} процентов.",
    "Поточна гучність: {percent} відсотків.",
    "The volume is at {percent} percent.",
)
BRIGHTNESS_SET = Message(
    "Яркость установлена на {percent} процентов.",
    "Яскравість встановлено на {percent} відсотків.",
    "Brightness set to {percent} percent.",
)
BRIGHTNESS_CHANGED = Message(
    "Яркость: {percent} процентов.", "Яскравість: {percent} відсотків.", "Brightness: {percent} percent."
)
BRIGHTNESS_CURRENT = Message(
    "Текущая яркость: {percent} процентов.",
    "Поточна яскравість: {percent} відсотків.",
    "The brightness is at {percent} percent.",
)
ASSISTANT_VOLUME_SET = Message(
    "Громкость голоса ассистента установлена на {percent} процентов.",
    "Гучність голосу асистента встановлено на {percent} відсотків.",
    "Assistant voice volume set to {percent} percent.",
)
ASSISTANT_VOLUME_CHANGED = Message(
    "Громкость голоса ассистента: {percent} процентов.",
    "Гучність голосу асистента: {percent} відсотків.",
    "Assistant voice volume: {percent} percent.",
)
ASSISTANT_VOLUME_CURRENT = Message(
    "Текущая громкость голоса ассистента: {percent} процентов.",
    "Поточна гучність голосу асистента: {percent} відсотків.",
    "The assistant voice volume is at {percent} percent.",
)
SOUND_OFF = Message("Звук выключен.", "Звук вимкнено.", "Sound is off.")
SOUND_ON = Message("Звук включён.", "Звук увімкнено.", "Sound is on.")
NAMED_WINDOW_MINIMIZED = Message("Окно {name} свёрнуто.", "Вікно {name} згорнуто.", "{name} window minimized.")
WINDOW_MINIMIZED = Message("Окно свёрнуто.", "Вікно згорнуто.", "Window minimized.")
FOLDER_CREATED = Message("Папка {path} создана.", "Папку {path} створено.", "Folder {path} created.")
FOLDER_MOVED = Message(
    "Папка перемещена: {source} → {destination}.",
    "Папку переміщено: {source} → {destination}.",
    "Folder moved: {source} → {destination}.",
)
FOLDER_DELETED = Message("Папка {path} удалена.", "Папку {path} видалено.", "Folder {path} deleted.")
FOLDER_PATH_NOT_ABSOLUTE = Message(
    "Назовите полный путь к папке, например «~/Загрузки/старое» — путь «{path}» неоднозначен.",
    "Назвіть повний шлях до папки, наприклад «~/Завантаження/старе» — шлях «{path}» неоднозначний.",
    'Please give the full folder path, for example "~/Downloads/old" — "{path}" is ambiguous.',
)
LAYOUT_SWITCHED = Message(
    "Раскладка переключена на {code}.", "Розкладку перемкнено на {code}.", "Keyboard layout switched to {code}."
)
NO_BATTERY = Message(
    "На этом устройстве нет батареи.", "На цьому пристрої немає батареї.", "This device has no battery."
)
BATTERY_LEVEL = Message(
    "Заряд батареи: {percent} процентов.", "Заряд батареї: {percent} відсотків.", "Battery: {percent} percent."
)
BATTERY_CHARGING = Message(
    "Заряд батареи: {percent} процентов (заряжается).",
    "Заряд батареї: {percent} відсотків (заряджається).",
    "Battery: {percent} percent (charging).",
)
DONE = Message("Готово.", "Готово.", "Done.")
UNKNOWN_ERROR = Message("неизвестная ошибка", "невідома помилка", "unknown error")
UNDONE = Message("Действие отменено", "Дію скасовано", "Undone")
REDONE = Message("Действие повторено", "Дію повторено", "Redone")
FORMATTED = Message("Форматирование применено", "Форматування застосовано", "Formatting applied")
ADDED = Message("Добавлено", "Додано", "Added")
DELETED = Message("Удалено", "Видалено", "Deleted")
OPENED = Message("Открыт {name}", "Відкрито {name}", "Opened {name}")
FILE = Message("файл", "файл", "a file")
FOLDER_EXISTS = Message("Папка уже существует: {path}", "Папка вже існує: {path}", "The folder already exists: {path}")
GNOME_LAYOUT_REPLACED = Message(
    "Раскладка переключена через gsettings (GNOME). Это заменяет весь список "
    "источников ввода на один — остальные ранее настроенные раскладки сброшены.",
    "Розкладку перемкнено через gsettings (GNOME). Це замінює весь список "
    "джерел введення на одне — інші раніше налаштовані розкладки скинуто.",
    "The layout was switched through gsettings (GNOME). This replaces the whole list of "
    "input sources with one, so the other layouts you had set up are gone.",
)
LOCALE_CHANGED = Message(
    "Локаль изменена. Полностью изменения вступят в силу после перезахода в систему.",
    "Локаль змінено. Повністю зміни набудуть чинності після повторного входу в систему.",
    "The system language is changed. It takes full effect after you log in again.",
)
LOCALE_CHANGE_STARTED = Message(
    "Смена языка системы запущена с правами администратора. Это подтверждает только "
    "запуск, а не завершение операции. Изменения полностью вступят в силу после выхода "
    "из системы и повторного входа, иногда — после перезагрузки.",
    "Зміну мови системи запущено з правами адміністратора. Це підтверджує лише "
    "запуск, а не завершення операції. Зміни повністю набудуть чинності після виходу "
    "із системи та повторного входу, іноді — після перезавантаження.",
    "The system language change was started with administrator rights. This confirms only "
    "the start, not the completion. It takes full effect after you sign out and back in, "
    "sometimes after a restart.",
)
UPDATES_AVAILABLE = Message(
    "Доступно обновлений: {count}.", "Доступно оновлень: {count}.", "Updates available: {count}."
)
NO_UPDATES = Message("Обновлений нет.", "Оновлень немає.", "There are no updates.")
NO_UPDATE_TOOL = Message(
    "Не удалось определить пакетный менеджер (нужен apt, dnf или pacman).",
    "Не вдалося визначити пакетний менеджер (потрібен apt, dnf або pacman).",
    "Could not find a package manager (apt, dnf or pacman is needed).",
)
CONFIRMATION_REQUIRED = Message(
    "Это действие требует подтверждения.", "Ця дія потребує підтвердження.", "This action needs confirmation."
)
DELETE_PATH_QUESTION = Message(
    "Безвозвратно удалить «{path}»? Скажите «да» или «нет».",
    "Безповоротно видалити «{path}»? Скажіть «так» або «ні».",
    "Permanently delete “{path}”? Say yes or no.",
)
CONFIRMATION_QUESTIONS: dict[str, Message] = {
    "shutdown": Message(
        "Выключить компьютер? Скажите «да» или «нет».",
        "Вимкнути комп'ютер? Скажіть «так» або «ні».",
        "Shut down the computer? Say yes or no.",
    ),
    "restart": Message(
        "Перезагрузить компьютер? Скажите «да» или «нет».",
        "Перезавантажити комп'ютер? Скажіть «так» або «ні».",
        "Restart the computer? Say yes or no.",
    ),
    "delete_folder": Message(
        "Удалить папку или файл безвозвратно? Скажите «да» или «нет».",
        "Видалити теку або файл безповоротно? Скажіть «так» або «ні».",
        "Permanently delete the folder or file? Say yes or no.",
    ),
    "switch_keyboard_layout": Message(
        "Переключить раскладку клавиатуры? Скажите «да» или «нет».",
        "Перемкнути розкладку клавіатури? Скажіть «так» або «ні».",
        "Switch the keyboard layout? Say yes or no.",
    ),
    "change_system_locale": Message(
        "Сменить язык системы? Скажите «да» или «нет».",
        "Змінити мову системи? Скажіть «так» або «ні».",
        "Change the system language? Say yes or no.",
    ),
    "run_command": Message(
        "Выполнить команду в терминале? Скажите «да» или «нет».",
        "Виконати команду в терміналі? Скажіть «так» або «ні».",
        "Run the terminal command? Say yes or no.",
    ),
    "password_store": Message(
        "Сохранить пароль в хранилище? Скажите «да» или «нет».",
        "Зберегти пароль у сховищі? Скажіть «так» або «ні».",
        "Save the password to the keyring? Say yes or no.",
    ),
    "password_get": Message(
        "Достать сохранённый пароль? Скажите «да» или «нет».",
        "Дістати збережений пароль? Скажіть «так» або «ні».",
        "Retrieve the saved password? Say yes or no.",
    ),
    "password_delete": Message(
        "Удалить сохранённый пароль? Скажите «да» или «нет».",
        "Видалити збережений пароль? Скажіть «так» або «ні».",
        "Delete the saved password? Say yes or no.",
    ),
}
CONFIRMATION_EXPIRED = Message(
    "Неизвестный или просроченный токен подтверждения.",
    "Невідомий або прострочений токен підтвердження.",
    "The confirmation token is unknown or has expired.",
)
COMMAND_CANCELLED = Message("Команда отменена.", "Команду скасовано.", "The command was cancelled.")
