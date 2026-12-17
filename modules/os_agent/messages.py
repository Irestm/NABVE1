from __future__ import annotations

from core.i18n import Message

WINDOW_UNKNOWN = Message(
    "не удалось определить активное окно.",
    "не вдалося визначити активне вікно.",
    "I couldn't tell which window is active.",
)
NO_WINDOW = Message("нет активного окна.", "немає активного вікна.", "there is no active window.")
WINDOW_UNREADABLE = Message(
    "не удалось прочитать интерфейс активного окна.",
    "не вдалося прочитати інтерфейс активного вікна.",
    "I couldn't read the interface of the active window.",
)
WINDOW_EMPTY = Message(
    "в активном окне не нашлось элементов для взаимодействия.",
    "в активному вікні не знайшлося елементів для взаємодії.",
    "there is nothing to interact with in the active window.",
)
NO_NEXT_STEP = Message(
    "не смог понять, что делать дальше.", "не зміг зрозуміти, що робити далі.", "I couldn't work out what to do next."
)
DONE = Message("Готово.", "Готово.", "Done.")
CANNOT_CONTINUE = Message("не смог продолжить.", "не зміг продовжити.", "I couldn't continue.")
ACTION_FAILED = Message(
    "не получилось выполнить действие на экране.",
    "не вдалося виконати дію на екрані.",
    "the action on the screen failed.",
)
