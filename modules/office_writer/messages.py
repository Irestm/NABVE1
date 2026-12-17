from __future__ import annotations

from core.i18n import Message
from core.system_messages import ADDED, DELETED, FORMATTED, REDONE, UNDONE

UNAVAILABLE = Message(
    "Не удалось подключиться к LibreOffice Writer, попробуй ещё раз через пару секунд.",
    "Не вдалося підключитися до LibreOffice Writer, спробуй ще раз за кілька секунд.",
    "Could not connect to LibreOffice Writer, try again in a couple of seconds.",
)
NOT_UNDERSTOOD = Message(
    "Не понял, что нужно сделать в Writer.",
    "Не зрозумів, що потрібно зробити у Writer.",
    "I didn't understand what to do in Writer.",
)
DOCUMENT = Message("документ", "документ", "a document")
NO_HEADINGS = Message("В документе нет заголовков.", "У документі немає заголовків.", "The document has no headings.")
OUTLINE = Message("Структура документа: {headings}", "Структура документа: {headings}", "Document outline: {headings}")
REPLIES: dict[str, Message] = {
    "save_document": Message("Документ сохранён", "Документ збережено", "Document saved"),
    "close_document": Message("Документ закрыт", "Документ закрито", "Document closed"),
    "undo": UNDONE,
    "redo": REDONE,
    "insert_text": Message("Готово", "Готово", "Done"),
    "replace_selection": Message("Готово", "Готово", "Done"),
    "delete_selection": Message("Выделенное удалено", "Виділене видалено", "Selection deleted"),
    "set_format": FORMATTED,
    "insert_heading": Message("Заголовок добавлен", "Заголовок додано", "Heading added"),
    "insert_list": Message("Список добавлен", "Список додано", "List added"),
    "insert_page_break": Message("Разрыв страницы вставлен", "Розрив сторінки вставлено", "Page break inserted"),
    "insert_table": Message("Таблица вставлена", "Таблицю вставлено", "Table inserted"),
    "table_insert_row": ADDED,
    "table_insert_column": ADDED,
    "table_delete_row": DELETED,
    "table_delete_column": DELETED,
}
