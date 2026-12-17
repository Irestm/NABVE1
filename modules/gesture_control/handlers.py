from __future__ import annotations

import asyncio
from typing import Any

from core.dispatcher import CommandDispatcher
from modules.gesture_control.controller import gesture_controller


async def _handle_gesture_start(_params: dict[str, Any]) -> dict[str, Any]:
    started = await asyncio.to_thread(gesture_controller.start)
    if not started:
        return {"active": True, "message": "Режим жестов уже включён."}
    return {"active": True, "message": "Включаю режим жестов."}


async def _handle_gesture_stop(_params: dict[str, Any]) -> dict[str, Any]:
    stopped = await asyncio.to_thread(gesture_controller.stop)
    if stopped:
        return {"active": False, "message": "Режим жестов выключен."}
    if gesture_controller.is_active():
        return {
            "active": True,
            "message": gesture_controller.last_error()
            or "Не удалось остановить режим жестов вовремя — попробуйте ещё раз.",
        }
    return {"active": False, "message": "Режим жестов и так выключен."}


async def _handle_gesture_calibrate(_params: dict[str, Any]) -> dict[str, Any]:
    if not gesture_controller.request_recalibration():
        raise RuntimeError("Сначала включите режим жестов — обучение идёт при активной камере.")
    return {"message": "Открываю обучение. Следуйте подсказкам на экране."}


async def _handle_gesture_calibrate_cancel(_params: dict[str, Any]) -> dict[str, Any]:
    if not gesture_controller.cancel_calibration():
        return {"message": "Обучение не запущено."}
    return {"message": "Закрываю обучение."}


async def _handle_gesture_training_done(_params: dict[str, Any]) -> dict[str, Any]:
    gesture_controller.announce("Молодец! Обучение пройдено, управление подстроено под вас.")
    return {"message": "Обучение завершено."}


def register_commands(dispatcher: CommandDispatcher) -> None:
    dispatcher.register(
        "gesture_start",
        _handle_gesture_start,
        dangerous=False,
        description="Включить режим управления курсором жестами через веб-камеру (ресурсоёмкий, opt-in).",
    )
    dispatcher.register(
        "gesture_stop",
        _handle_gesture_stop,
        dangerous=False,
        description="Выключить режим жестов и освободить камеру.",
    )
    dispatcher.register(
        "gesture_calibrate",
        _handle_gesture_calibrate,
        dangerous=False,
        description="Открыть игру-обучалку жестам (тренажёр, ничего не настраивает; режим жестов должен быть активен).",
    )
    dispatcher.register(
        "gesture_calibrate_cancel",
        _handle_gesture_calibrate_cancel,
        dangerous=False,
        description="Закрыть игру-обучалку жестам.",
    )
    dispatcher.register(
        "gesture_training_done",
        _handle_gesture_training_done,
        dangerous=False,
        description="Служебная: озвучить завершение игры «Обучение» (шлёт фронтенд).",
    )
