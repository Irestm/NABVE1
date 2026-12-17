from __future__ import annotations

from core.i18n import Message
from core.system_messages import ADDED, DELETED, FORMATTED, REDONE, UNDONE

UNAVAILABLE = Message(
    "Не удалось подключиться к LibreOffice Calc, попробуй ещё раз через пару секунд.",
    "Не вдалося підключитися до LibreOffice Calc, спробуй ще раз за кілька секунд.",
    "Could not connect to LibreOffice Calc, try again in a couple of seconds.",
)
NOT_UNDERSTOOD = Message(
    "Не понял, что нужно сделать в Calc.",
    "Не зрозумів, що потрібно зробити у Calc.",
    "I didn't understand what to do in Calc.",
)
SHEET_ADDED = Message("Добавлен лист {name}", "Додано аркуш {name}", "Added sheet {name}")
REPLIES: dict[str, Message] = {
    "save_spreadsheet": Message("Таблица сохранена", "Таблицю збережено", "Spreadsheet saved"),
    "close_spreadsheet": Message("Таблица закрыта", "Таблицю закрито", "Spreadsheet closed"),
    "calc_undo": UNDONE,
    "calc_redo": REDONE,
    "set_cell_value": Message("Готово", "Готово", "Done"),
    "clear_range": Message("Очищено", "Очищено", "Cleared"),
    "set_formula": Message("Формула вставлена", "Формулу вставлено", "Formula inserted"),
    "set_cell_format": FORMATTED,
    "sheet_insert_row": ADDED,
    "sheet_insert_column": ADDED,
    "sheet_delete_row": DELETED,
    "sheet_delete_column": DELETED,
    "sheet_rename": Message("Лист переименован", "Аркуш перейменовано", "Sheet renamed"),
    "sheet_switch": Message("Переключено на другой лист", "Перемкнено на інший аркуш", "Switched to another sheet"),
}
