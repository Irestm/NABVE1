from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ParamField:
    name: str
    type: str
    label: str
    min: float | None = None
    max: float | None = None
    options: tuple[str, ...] | None = None
    optional: bool = False


@dataclass(frozen=True)
class CommandUIMeta:
    label: str
    icon: str
    params_schema: tuple[ParamField, ...] | None
    group: str = "misc"


GROUP_LABELS: dict[str, str] = {
    "power": "Питание и система",
    "sound": "Звук",
    "windows": "Окна и вкладки",
    "files": "Файлы",
    "time_lang": "Время и язык",
    "modes": "Режимы",
}
GROUP_ORDER: tuple[str, ...] = ("power", "sound", "windows", "files", "time_lang", "modes")


COMMAND_UI_METADATA: dict[str, CommandUIMeta] = {
    "shutdown": CommandUIMeta("Выключить ПК", "Power", None, group="power"),
    "restart": CommandUIMeta("Перезагрузить ПК", "RefreshCw", None, group="power"),
    "lock_screen": CommandUIMeta("Заблокировать экран", "Lock", None, group="power"),
    "suspend": CommandUIMeta("Режим сна", "Moon", None, group="power"),
    "set_power_profile": CommandUIMeta(
        "Профиль питания",
        "BatteryCharging",
        (
            ParamField(
                "mode",
                "select",
                "Профиль",
                options=("Экономия энергии", "Сбалансированный", "Производительность"),
            ),
        ),
        group="power",
    ),
    "get_battery_status": CommandUIMeta("Проверить заряд батареи", "Battery", None, group="power"),
    "check_system_updates": CommandUIMeta("Проверить обновления", "DownloadCloud", None, group="power"),
    "software_install": CommandUIMeta(
        "Установить программу",
        "PackagePlus",
        (ParamField("app", "text", "Название программы"),),
        group="power",
    ),
    "set_volume": CommandUIMeta(
        "Громкость",
        "Volume2",
        (ParamField("percent", "number", "Громкость, %", min=0, max=100),),
        group="sound",
    ),
    "toggle_mute": CommandUIMeta("Заглушить/включить звук", "VolumeX", None, group="sound"),
    "minimize_window": CommandUIMeta("Скрыть окно", "Minimize2", None, group="windows"),
    "close_os_window": CommandUIMeta("Закрыть окно", "X", None, group="windows"),
    "close_browser_tab": CommandUIMeta("Закрыть вкладку", "X", None, group="windows"),
    "create_folder": CommandUIMeta(
        "Создать папку",
        "FolderPlus",
        (ParamField("path", "text", "Путь к папке"),),
        group="files",
    ),
    "move_folder": CommandUIMeta(
        "Переместить папку",
        "FolderInput",
        (
            ParamField("source", "text", "Откуда"),
            ParamField("destination", "text", "Куда"),
        ),
        group="files",
    ),
    "delete_folder": CommandUIMeta(
        "Удалить папку",
        "Trash2",
        (ParamField("path", "text", "Путь к папке"),),
        group="files",
    ),
    "switch_keyboard_layout": CommandUIMeta(
        "Сменить раскладку",
        "Languages",
        (ParamField("language_code", "select", "Язык", options=("ru", "uk", "en")),),
        group="time_lang",
    ),
    "toggle_timer": CommandUIMeta(
        "Таймер",
        "Timer",
        (ParamField("minutes", "number", "Минут (пусто — отменить все активные)", min=1, max=180, optional=True),),
        group="time_lang",
    ),
    "toggle_stopwatch": CommandUIMeta("Секундомер", "Watch", None, group="time_lang"),
    "start_board_game": CommandUIMeta(
        "Режим игры",
        "Gamepad2",
        (ParamField("game", "select", "Игра", options=("Шахматы", "Шашки")),),
        group="modes",
    ),
    "discussion_start": CommandUIMeta("Режим дискуссии", "MessagesSquare", None, group="modes"),
}
