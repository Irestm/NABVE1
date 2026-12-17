from __future__ import annotations

from core.i18n import Message
from core.system_messages import FORMATTED, REDONE, UNDONE

UNAVAILABLE = Message(
    "Не удалось подключиться к LibreOffice Impress, попробуй ещё раз через пару секунд.",
    "Не вдалося підключитися до LibreOffice Impress, спробуй ще раз за кілька секунд.",
    "Could not connect to LibreOffice Impress, try again in a couple of seconds.",
)
NOT_UNDERSTOOD = Message(
    "Не понял, что нужно сделать в Impress.",
    "Не зрозумів, що потрібно зробити в Impress.",
    "I didn't understand what to do in Impress.",
)
SLIDE_ADDED = Message("Добавлен слайд {index}", "Додано слайд {index}", "Added slide {index}")
REPLIES: dict[str, Message] = {
    "save_presentation": Message("Презентация сохранена", "Презентацію збережено", "Presentation saved"),
    "close_presentation": Message("Презентация закрыта", "Презентацію закрито", "Presentation closed"),
    "impress_undo": UNDONE,
    "impress_redo": REDONE,
    "delete_slide": Message("Слайд удалён", "Слайд видалено", "Slide deleted"),
    "duplicate_slide": Message("Слайд продублирован", "Слайд продубльовано", "Slide duplicated"),
    "go_to_slide": Message("Переключено на другой слайд", "Перемкнено на інший слайд", "Switched to another slide"),
    "set_slide_title": Message("Заголовок обновлён", "Заголовок оновлено", "Title updated"),
    "set_slide_body": Message("Текст слайда обновлён", "Текст слайда оновлено", "Slide text updated"),
    "set_slide_layout": Message("Макет слайда изменён", "Макет слайда змінено", "Slide layout changed"),
    "set_slide_text_format": FORMATTED,
}
