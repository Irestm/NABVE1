from __future__ import annotations

from core.i18n import Message

SCRIPT_NOT_FOUND = Message("Текст не найден", "Текст не знайдено", "Script not found")
TITLE_REQUIRED = Message("Введите название текста", "Введіть назву тексту", "Enter a script title")
UNSUPPORTED_FILE = Message(
    "Можно открыть файлы DOCX и ODT", "Можна відкрити файли DOCX і ODT", "Only DOCX and ODT files can be opened"
)
FILE_TOO_LARGE = Message("Файл слишком большой", "Файл завеликий", "The file is too large")
DAMAGED_FILE = Message(
    "Не получилось прочитать файл — возможно, он повреждён",
    "Не вдалося прочитати файл — можливо, його пошкоджено",
    "The file could not be read, it may be damaged",
)
