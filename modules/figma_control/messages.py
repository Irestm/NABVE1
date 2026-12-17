from __future__ import annotations

from core.i18n import Message

FAILED = Message(
    "Не удалось выполнить команду в Figma.", "Не вдалося виконати команду у Figma.", "The Figma command failed."
)
NOT_FOCUSED = Message(
    "Не выполняю: активное окно сейчас не Figma.",
    "Не виконую: активне вікно зараз не Figma.",
    "I won't do that: the active window is not Figma.",
)
UNSUPPORTED = Message(
    "Не могу выполнить эту команду в Figma.",
    "Не можу виконати цю команду у Figma.",
    "I can't run this command in Figma.",
)
MISSING_COMPONENT = Message(
    "Не могу выполнить эту команду в Figma: не хватает нужного компонента на компьютере.",
    "Не можу виконати цю команду у Figma: на комп'ютері бракує потрібного компонента.",
    "I can't run this command in Figma: a required component is missing on this computer.",
)
NOT_UNDERSTOOD_MALE = Message(
    "Не понял, что нужно сделать в Figma.",
    "Не зрозумів, що потрібно зробити у Figma.",
    "I didn't understand what to do in Figma.",
)
NOT_UNDERSTOOD_FEMALE = Message(
    "Не поняла, что нужно сделать в Figma.",
    "Не зрозуміла, що потрібно зробити у Figma.",
    "I didn't understand what to do in Figma.",
)
SCREEN_REPLIES: dict[str, Message] = {
    "create_rectangle": Message(
        "Прямоугольник создан через управление экраном.",
        "Прямокутник створено через керування екраном.",
        "Rectangle created through screen control.",
    ),
    "create_frame": Message(
        "Фрейм создан через управление экраном.",
        "Фрейм створено через керування екраном.",
        "Frame created through screen control.",
    ),
    "create_text": Message(
        "Текст создан через управление экраном.",
        "Текст створено через керування екраном.",
        "Text created through screen control.",
    ),
    "select_layer": Message(
        "Слой «{name}» выделен через управление экраном.",
        "Шар «{name}» виділено через керування екраном.",
        "Layer “{name}” selected through screen control.",
    ),
    "group_selection": Message(
        "Слои сгруппированы через управление экраном.",
        "Шари згруповано через керування екраном.",
        "Layers grouped through screen control.",
    ),
    "delete_layer": Message(
        "Слой удалён через управление экраном.",
        "Шар видалено через керування екраном.",
        "Layer deleted through screen control.",
    ),
    "undo": Message(
        "Отменено через управление экраном.", "Скасовано через керування екраном.", "Undone through screen control."
    ),
    "redo": Message(
        "Повторено через управление экраном.", "Повторено через керування екраном.", "Redone through screen control."
    ),
    "align": Message(
        "Выравнивание выполнено через управление экраном.",
        "Вирівнювання виконано через керування екраном.",
        "Aligned through screen control.",
    ),
}
