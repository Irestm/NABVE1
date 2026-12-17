from __future__ import annotations

from core.i18n import Message
from core.system_messages import REDONE, UNDONE

NOT_CONNECTED = Message(
    "Blender не подключён, запусти его с активным аддоном.",
    "Blender не підключено, запусти його з активним аддоном.",
    "Blender is not connected, start it with the add-on enabled.",
)
WHICH_OBJECT = Message(
    "Не понимаю, к какому объекту это относится — сначала назови его или создай в Blender.",
    "Не розумію, якого об'єкта це стосується — спочатку назви його або створи в Blender.",
    "I don't know which object you mean. Name it or create it in Blender first.",
)
NOT_UNDERSTOOD = Message(
    "Не удалось распознать команду для Blender.",
    "Не вдалося розпізнати команду для Blender.",
    "I couldn't recognize the Blender command.",
)
ERROR = Message("Ошибка в Blender: {error}", "Помилка в Blender: {error}", "Blender error: {error}")
OBJECT_CREATED = Message(
    "Готово, создан объект {name}", "Готово, створено об'єкт {name}", "Done, created object {name}"
)
COPY_CREATED = Message("Создана копия: {name}", "Створено копію: {name}", "Created a copy: {name}")
OBJECT_RENAMED = Message("Объект переименован в {name}", "Об'єкт перейменовано на {name}", "Object renamed to {name}")
MATERIAL_CREATED = Message("Материал {name} создан", "Матеріал {name} створено", "Material {name} created")
MODIFIER_ADDED = Message("Модификатор {name} добавлен", "Модифікатор {name} додано", "Modifier {name} added")
CURRENT_FRAME = Message("Текущий кадр: {frame}", "Поточний кадр: {frame}", "Current frame: {frame}")
NAMED_OBJECT_REPLIES: dict[str, Message] = {
    "delete_object": Message("Объект {name} удалён", "Об'єкт {name} видалено", "Object {name} deleted"),
    "move_object": Message("Объект {name} перемещён", "Об'єкт {name} переміщено", "Object {name} moved"),
    "rotate_object": Message("Объект {name} повёрнут", "Об'єкт {name} повернуто", "Object {name} rotated"),
    "scale_object": Message("Размер объекта {name} изменён", "Розмір об'єкта {name} змінено", "Object {name} resized"),
    "select_object": Message("Выделен объект {name}", "Виділено об'єкт {name}", "Selected object {name}"),
}
RENDER_UNKNOWN = Message(
    "Не удалось определить статус рендера", "Не вдалося визначити статус рендера", "Could not tell the render status"
)
RENDER_STATES: dict[str, Message] = {
    "running": Message("Рендер ещё выполняется", "Рендер ще виконується", "The render is still running"),
    "done": Message("Рендер завершён", "Рендер завершено", "The render is finished"),
    "failed": Message(
        "Рендер завершился с ошибкой: {error}", "Рендер завершився з помилкою: {error}", "The render failed: {error}"
    ),
    "cancelled": Message("Рендер отменён", "Рендер скасовано", "The render was cancelled"),
    "idle": Message("Рендер ещё не запускался", "Рендер ще не запускався", "No render has been started yet"),
}
REPLIES: dict[str, Message] = {
    "remove_modifier": Message("Модификатор удалён", "Модифікатор видалено", "Modifier removed"),
    "apply_modifier": Message("Модификатор применён", "Модифікатор застосовано", "Modifier applied"),
    "assign_material": Message("Материал назначен", "Матеріал призначено", "Material assigned"),
    "switch_mode": Message("Режим переключён", "Режим перемкнено", "Mode switched"),
    "switch_viewport_shading": Message(
        "Отображение вьюпорта изменено", "Відображення в'юпорта змінено", "Viewport shading changed"
    ),
    "insert_keyframe": Message("Ключевой кадр добавлен", "Ключовий кадр додано", "Keyframe added"),
    "start_render": Message("Рендер запущен", "Рендер запущено", "Render started"),
    "save_file": Message("Файл сохранён", "Файл збережено", "File saved"),
    "open_file": Message("Файл открыт", "Файл відкрито", "File opened"),
    "undo": UNDONE,
    "redo": REDONE,
}
