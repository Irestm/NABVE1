from __future__ import annotations

import asyncio
from typing import Any

from core import system_messages
from core.dispatcher import CommandDispatcher
from core.i18n import t
from core.os_adapter import get_os_adapter


async def _handle_ui_action(params: dict[str, Any]) -> dict[str, Any]:
    """A dumb executor, exactly like core/dispatcher.py's _handle_open_app —
    it never grounds anything itself. By the time this runs, `steps` is
    already a list of fully-resolved, plain-primitive action dicts (see
    modules.ui_automation.service_layer.to_command_params); the actual
    grounding (free text -> which element, via
    modules.ui_automation.service_layer.ground_instruction) happens earlier,
    in the pre-dispatch hook of core/voice/flows/screen_actions.py or
    core/voice/web_pipeline.py, exactly where open_app/open_media/
    schedule_event's own param resolution happens for those commands."""
    steps = params.get("steps")
    if not steps or not isinstance(steps, list):
        raise ValueError("Не указаны шаги действия.")

    adapter = get_os_adapter()
    for step in steps:
        action = step.get("action")
        if action == "click":
            await asyncio.to_thread(adapter.click, int(step["x"]), int(step["y"]), step.get("button", "left"))
        elif action == "type_text":
            await asyncio.to_thread(adapter.type_text, step["text"])
        elif action == "press_key":
            await asyncio.to_thread(adapter.press_key, step["key"])
        else:
            raise ValueError(f"Неизвестное действие шага ui_action: «{action}».")

    return {"steps": steps, "message": params.get("announcement") or t(system_messages.DONE)}


def register_commands(dispatcher: CommandDispatcher) -> None:
    dispatcher.register(
        "ui_action",
        _handle_ui_action,
        dangerous=True,
        description=(
            "Кликнуть, напечатать текст или нажать клавишу в текущем активном окне приложения, "
            "автоматически привязываясь к его видимому интерфейсу по тексту инструкции (raw_text) "
            "— например «нажми на тренды», «напечатай текст письма». Использовать для любого запроса "
            "взаимодействовать с тем, что сейчас открыто/в фокусе у пользователя, если не подходит "
            "никакая другая команда."
        ),
    )
