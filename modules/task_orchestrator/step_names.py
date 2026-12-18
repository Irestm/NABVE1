from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from core.i18n import Message, t

_STEP_NAMES: dict[str, tuple[Message, str | None]] = {
    "open_app": (Message("открыть «{value}»", "відкрити «{value}»", "open “{value}”"), "target"),
    "close_app": (Message("закрыть «{value}»", "закрити «{value}»", "close “{value}”"), "target"),
    "focus_window": (
        Message("перейти к окну «{value}»", "перейти до вікна «{value}»", "switch to “{value}”"),
        "title",
    ),
    "create_folder": (
        Message("создать папку «{value}»", "створити папку «{value}»", "create the folder “{value}”"),
        "path",
    ),
    "delete_folder": (Message("удалить «{value}»", "видалити «{value}»", "delete “{value}”"), "path"),
    "move_folder": (Message("переместить «{value}»", "перемістити «{value}»", "move “{value}”"), "source"),
    "type_text": (Message("напечатать «{value}»", "надрукувати «{value}»", "type “{value}”"), "text"),
    "press_key": (Message("нажать «{value}»", "натиснути «{value}»", "press “{value}”"), "key"),
    "set_volume": (Message("громкость {value}%", "гучність {value}%", "volume {value}%"), "percent"),
    "set_brightness": (Message("яркость {value}%", "яскравість {value}%", "brightness {value}%"), "percent"),
    "change_volume": (Message("изменить громкость", "змінити гучність", "change the volume"), None),
    "change_brightness": (Message("изменить яркость", "змінити яскравість", "change the brightness"), None),
    "mute": (Message("выключить звук", "вимкнути звук", "mute the sound"), None),
    "unmute": (Message("включить звук", "увімкнути звук", "unmute the sound"), None),
    "toggle_mute": (Message("переключить звук", "перемкнути звук", "toggle the sound"), None),
    "list_windows": (Message("показать список окон", "показати список вікон", "list the windows"), None),
    "minimize_window": (Message("свернуть окно", "згорнути вікно", "minimize the window"), None),
    "close_os_window": (Message("закрыть окно", "закрити вікно", "close the window"), None),
    "close_browser_tab": (Message("закрыть вкладку", "закрити вкладку", "close the tab"), None),
    "lock_screen": (Message("заблокировать экран", "заблокувати екран", "lock the screen"), None),
    "suspend": (Message("спящий режим", "режим сну", "sleep"), None),
    "shutdown": (Message("выключить компьютер", "вимкнути комп'ютер", "shut down the computer"), None),
    "restart": (Message("перезагрузить компьютер", "перезавантажити комп'ютер", "restart the computer"), None),
    "switch_keyboard_layout": (
        Message("сменить раскладку", "змінити розкладку", "switch the keyboard layout"),
        None,
    ),
    "change_system_locale": (
        Message("сменить язык системы", "змінити мову системи", "change the system language"),
        None,
    ),
    "weather_get": (Message("узнать погоду", "дізнатися погоду", "check the weather"), None),
    "calendar_create_event": (
        Message("добавить событие «{value}»", "додати подію «{value}»", "add the event “{value}”"),
        "title",
    ),
    "software_install": (Message("установить «{value}»", "встановити «{value}»", "install “{value}”"), "app"),
    "run_command": (
        Message("выполнить в терминале «{value}»", "виконати в терміналі «{value}»", "run “{value}” in the terminal"),
        "command",
    ),
}


def step_name(command: str, params: Mapping[str, Any], language: str) -> str:
    """What a plan step does, in plain words; the command's own name when it
    has none or the parameter to show is missing."""
    known = _STEP_NAMES.get(command)
    if known is None:
        return command.replace("_", " ")
    message, key = known
    if key is None:
        return t(message, language)
    value = str(params.get(key) or "").strip()
    return t(message, language, value=value) if value else command.replace("_", " ")
