from __future__ import annotations

from core.i18n import Message, Plural

UNAVAILABLE = Message(
    "Не удалось подключиться к LibreOffice Base, попробуй ещё раз через пару секунд.",
    "Не вдалося підключитися до LibreOffice Base, спробуй ще раз за кілька секунд.",
    "Could not connect to LibreOffice Base, try again in a couple of seconds.",
)
NOT_UNDERSTOOD = Message(
    "Не понял, что нужно сделать с базой данных.",
    "Не зрозумів, що потрібно зробити з базою даних.",
    "I didn't understand what to do with the database.",
)
NO_ROWS = Message("Записей не найдено.", "Записів не знайдено.", "No records found.")
ROWS_FOUND = Message("Нашёл {count} {records}.", "Знайшов {count} {records}.", "Found {count} {records}.")
RECORDS = Plural(("запись", "записи", "записей"), ("запис", "записи", "записів"), ("record", "records"))
DATABASE_OPENED = Message("Открыта база {name}", "Відкрито базу {name}", "Opened database {name}")
TABLE_CREATED = Message("Таблица {name} создана", "Таблицю {name} створено", "Table {name} created")
TABLE_DELETED = Message("Таблица {name} удалена", "Таблицю {name} видалено", "Table {name} deleted")
TABLES = Message("Таблицы: {tables}", "Таблиці: {tables}", "Tables: {tables}")
NO_TABLES = Message("В базе нет таблиц.", "У базі немає таблиць.", "The database has no tables.")
REPLIES: dict[str, Message] = {
    "save_database": Message("База данных сохранена", "Базу даних збережено", "Database saved"),
    "close_database": Message("База данных закрыта", "Базу даних закрито", "Database closed"),
    "insert_row": Message("Запись добавлена", "Запис додано", "Record added"),
    "update_rows": Message("Записи обновлены", "Записи оновлено", "Records updated"),
    "delete_rows": Message("Записи удалены", "Записи видалено", "Records deleted"),
}
