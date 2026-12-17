from __future__ import annotations

from core.i18n import Message
from core.system_messages import REDONE, UNDONE

UNAVAILABLE = Message(
    "Не удалось подключиться к блокноту, попробуй ещё раз через пару секунд.",
    "Не вдалося підключитися до блокнота, спробуй ще раз за кілька секунд.",
    "Could not connect to the notebook, try again in a couple of seconds.",
)
NOT_UNDERSTOOD = Message(
    "Не понял, что нужно сделать с блокнотом.",
    "Не зрозумів, що потрібно зробити з блокнотом.",
    "I didn't understand what to do with the notebook.",
)
NO_SECTIONS = Message(
    "В блокноте пока нет разделов.", "У блокноті поки немає розділів.", "The notebook has no sections yet."
)
SECTION = Message("Раздел: {text}", "Розділ: {text}", "Section: {text}")
PAGE = Message("Страница: {text}", "Сторінка: {text}", "Page: {text}")
OUTLINE = Message("Структура блокнота: {headings}", "Структура блокнота: {headings}", "Notebook outline: {headings}")
REPLIES: dict[str, Message] = {
    "open_notebook": Message("Блокнот открыт", "Блокнот відкрито", "Notebook opened"),
    "save_notebook": Message("Блокнот сохранён", "Блокнот збережено", "Notebook saved"),
    "close_notebook": Message("Блокнот закрыт", "Блокнот закрито", "Notebook closed"),
    "undo": UNDONE,
    "redo": REDONE,
    "create_section": Message("Раздел добавлен", "Розділ додано", "Section added"),
    "create_page": Message("Страница добавлена", "Сторінку додано", "Page added"),
    "write_text": Message("Готово", "Готово", "Done"),
}
