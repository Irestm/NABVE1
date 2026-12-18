from __future__ import annotations

import asyncio
import os
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import PurePosixPath, PureWindowsPath
from typing import Any

from core import system_messages as msg
from core.capabilities import CAPABILITIES_MESSAGES
from core.confirmation_question import confirmation_question
from core.errors import UserFacingError
from core.i18n import t
from core.log_redaction import redact
from core.logger import get_logger
from core.models import (
    GENERIC_EXECUTED_MESSAGE,
    GENERIC_FAILED_MESSAGE,
    CommandDescriptor,
    CommandResponse,
    CommandStatus,
)
from core.os_adapter import get_os_adapter

logger = get_logger(__name__)

CommandHandler = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]
ResponseHandler = Callable[[CommandResponse], Awaitable[CommandResponse]]


@dataclass
class PendingConfirmation:
    command: str
    params: dict[str, Any]
    created_at: float
    then: ResponseHandler | None = None
    declined: str | None = None


class UnknownCommandError(Exception):
    pass


class CommandDispatcher:
    def __init__(self, confirmation_ttl_seconds: int = 60) -> None:
        self._handlers: dict[str, CommandHandler] = {}
        self._dangerous: set[str] = set()
        self._descriptions: dict[str, str] = {}
        self._pending: dict[str, PendingConfirmation] = {}
        self._confirmation_ttl = confirmation_ttl_seconds

    def register(
        self,
        name: str,
        handler: CommandHandler,
        *,
        dangerous: bool = False,
        description: str = "",
    ) -> None:
        if name in self._handlers:
            raise ValueError(f"Command '{name}' is already registered")
        self._handlers[name] = handler
        self._descriptions[name] = description
        if dangerous:
            self._dangerous.add(name)

    def unregister(self, name: str) -> None:
        self._handlers.pop(name, None)
        self._descriptions.pop(name, None)
        self._dangerous.discard(name)

    def is_registered(self, name: str) -> bool:
        return name in self._handlers

    def is_dangerous(self, name: str) -> bool:
        return name in self._dangerous

    def list_commands(self) -> list[CommandDescriptor]:
        return [
            CommandDescriptor(
                name=name,
                dangerous=name in self._dangerous,
                description=self._descriptions.get(name, ""),
            )
            for name in sorted(self._handlers)
        ]

    def _purge_expired(self) -> None:
        now = time.monotonic()
        expired = [
            token for token, pending in self._pending.items() if now - pending.created_at > self._confirmation_ttl
        ]
        for token in expired:
            del self._pending[token]

    async def dispatch(self, command: str, params: dict[str, Any]) -> CommandResponse:
        if command not in self._handlers:
            raise UnknownCommandError(command)

        if command in self._dangerous:
            question = confirmation_question(command, params) or t(msg.CONFIRMATION_REQUIRED)
            return self.request_confirmation(command, params, question)

        return await self._execute(command, params)

    def request_confirmation(
        self,
        command: str,
        params: dict[str, Any],
        question: str,
        *,
        then: ResponseHandler | None = None,
        declined: str | None = None,
    ) -> CommandResponse:
        """Holds `command` until confirm() is called with the returned token.
        After a "yes", `then` gets the command's response and may replace it,
        for example with a question about what follows."""
        if command not in self._handlers:
            raise UnknownCommandError(command)
        self._purge_expired()
        token = uuid.uuid4().hex
        self._pending[token] = PendingConfirmation(
            command=command, params=params, created_at=time.monotonic(), then=then, declined=declined
        )
        logger.info("Command '%s' requires confirmation (token=%s)", command, token)
        return CommandResponse(
            status=CommandStatus.CONFIRMATION_REQUIRED, command=command, message=question, token=token
        )

    async def dispatch_preconfirmed(self, command: str, params: dict[str, Any]) -> CommandResponse:
        """Runs `command` immediately, skipping the dangerous-command
        confirmation gate. The only caller is modules/delayed_execution: a
        command scheduled with "выключи компьютер через час" was already
        confirmed out loud when the user asked for it, and there is nobody to
        answer a fresh prompt when the timer elapses. Non-dangerous commands
        go through here unchanged — it is just dispatch() minus the gate."""
        if command not in self._handlers:
            raise UnknownCommandError(command)
        return await self._execute(command, params)

    async def confirm(self, token: str, approved: bool) -> CommandResponse:
        self._purge_expired()
        pending = self._pending.pop(token, None)
        if pending is None:
            return CommandResponse(
                status=CommandStatus.FAILED,
                command="",
                message=t(msg.CONFIRMATION_EXPIRED),
            )

        if not approved:
            logger.info("Command '%s' cancelled by user (token=%s)", pending.command, token)
            return CommandResponse(
                status=CommandStatus.CANCELLED,
                command=pending.command,
                message=pending.declined or t(msg.COMMAND_CANCELLED),
            )

        response = await self._execute(pending.command, pending.params)
        return response if pending.then is None else await pending.then(response)

    async def _execute(self, command: str, params: dict[str, Any]) -> CommandResponse:
        handler = self._handlers[command]
        try:
            result = await handler(params)
            logger.info("Command '%s' executed with params=%s", command, redact(params))
            message = result.get("message") if isinstance(result, dict) else None
            return CommandResponse(
                status=CommandStatus.EXECUTED,
                command=command,
                message=message or GENERIC_EXECUTED_MESSAGE,
                result=result,
            )
        except Exception as exc:
            logger.exception("Command '%s' failed", command)
            message = str(exc) if isinstance(exc, (ValueError, RuntimeError)) else GENERIC_FAILED_MESSAGE
            return CommandResponse(
                status=CommandStatus.FAILED,
                command=command,
                message=message,
                explained=isinstance(exc, UserFacingError),
            )


_POWER_EXECUTABLES: frozenset[str] = frozenset(
    {"poweroff", "reboot", "shutdown", "halt", "systemctl", "init", "telinit", "loginctl", "kexec", "logoff"}
)


def _is_power_executable(target: str) -> bool:
    tokens = target.strip().split()
    if not tokens:
        return False
    name = tokens[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
    if name.endswith(".exe"):
        name = name[: -len(".exe")]
    return name in _POWER_EXECUTABLES


async def _handle_open_app(params: dict[str, Any]) -> dict[str, Any]:
    target = params.get("target")
    if not target:
        raise ValueError("Не указано, что открыть.")
    if _is_power_executable(target):
        raise UserFacingError(t(msg.POWER_APP_REFUSED))
    from modules.app_catalog.catalog import find_launch_argv

    adapter = get_os_adapter()
    catalog_argv = await asyncio.to_thread(find_launch_argv, target)
    if catalog_argv and _is_power_executable(catalog_argv[0]):
        raise UserFacingError(t(msg.POWER_APP_REFUSED))
    if catalog_argv:
        success = await asyncio.to_thread(adapter.open_application, target, catalog_argv)
    else:
        success = await asyncio.to_thread(adapter.open_application, target)
    if not success:
        raise UserFacingError(t(msg.APP_NOT_OPENED, target=target))
    return {"target": target}


async def _handle_close_app(params: dict[str, Any]) -> dict[str, Any]:
    target = params.get("target")
    if not target:
        raise ValueError("Не указано, что закрыть.")
    adapter = get_os_adapter()
    success = await asyncio.to_thread(adapter.close_application, target)
    if not success:
        raise UserFacingError(t(msg.APP_NOT_RUNNING, target=target))
    return {"target": target}


async def _handle_shutdown(_params: dict[str, Any]) -> dict[str, Any]:
    adapter = get_os_adapter()
    await asyncio.to_thread(adapter.shutdown)
    return {}


async def _handle_restart(_params: dict[str, Any]) -> dict[str, Any]:
    adapter = get_os_adapter()
    await asyncio.to_thread(adapter.restart)
    return {}


async def _handle_lock_screen(_params: dict[str, Any]) -> dict[str, Any]:
    adapter = get_os_adapter()
    await asyncio.to_thread(adapter.lock_screen)
    return {"message": t(msg.SCREEN_LOCKED)}


async def _handle_suspend(_params: dict[str, Any]) -> dict[str, Any]:
    adapter = get_os_adapter()
    await asyncio.to_thread(adapter.suspend)
    return {"message": t(msg.SUSPENDING)}


_POWER_PROFILE_ALIASES: dict[str, str] = {
    "power-saver": "power-saver",
    "power_saver": "power-saver",
    "powersave": "power-saver",
    "экономия": "power-saver",
    "экономия энергии": "power-saver",
    "энергосбережение": "power-saver",
    "balanced": "balanced",
    "баланс": "balanced",
    "сбалансированный": "balanced",
    "обычный": "balanced",
    "performance": "performance",
    "производительность": "performance",
    "макс": "performance",
    "максимальная производительность": "performance",
}


async def _handle_set_power_profile(params: dict[str, Any]) -> dict[str, Any]:
    raw = str(params.get("mode") or params.get("profile") or "").strip().lower()
    profile = _POWER_PROFILE_ALIASES.get(raw)
    if profile is None:
        raise ValueError("Не указан профиль питания (экономия / баланс / производительность).")
    adapter = get_os_adapter()
    await asyncio.to_thread(adapter.set_power_profile, profile)
    return {"profile": profile, "message": t(msg.POWER_PROFILE_SET, profile=t(msg.POWER_PROFILES[profile]))}


async def _handle_get_power_profile(_params: dict[str, Any]) -> dict[str, Any]:
    adapter = get_os_adapter()
    profile = await asyncio.to_thread(adapter.get_power_profile)
    label = msg.POWER_PROFILES.get(profile)
    return {"profile": profile, "message": t(msg.POWER_PROFILE_CURRENT, profile=t(label) if label else profile)}


async def _handle_click(params: dict[str, Any]) -> dict[str, Any]:
    x, y = params.get("x"), params.get("y")
    if x is None or y is None:
        raise ValueError("Не указаны координаты x и y.")
    button = params.get("button", "left")
    adapter = get_os_adapter()
    await asyncio.to_thread(adapter.click, int(x), int(y), button)
    return {"x": x, "y": y, "button": button}


async def _handle_move_mouse(params: dict[str, Any]) -> dict[str, Any]:
    x, y = params.get("x"), params.get("y")
    if x is None or y is None:
        raise ValueError("Не указаны координаты x и y.")
    adapter = get_os_adapter()
    await asyncio.to_thread(adapter.move_mouse, int(x), int(y))
    return {"x": x, "y": y}


async def _handle_type_text(params: dict[str, Any]) -> dict[str, Any]:
    text = params.get("text")
    if not text:
        raise ValueError("Не указан текст для ввода.")
    adapter = get_os_adapter()
    await asyncio.to_thread(adapter.type_text, text)
    return {"text": text}


async def _handle_press_key(params: dict[str, Any]) -> dict[str, Any]:
    key = params.get("key")
    if not key:
        raise ValueError("Не указана клавиша.")
    adapter = get_os_adapter()
    await asyncio.to_thread(adapter.press_key, key)
    return {"key": key}


async def _handle_list_windows(_params: dict[str, Any]) -> dict[str, Any]:
    adapter = get_os_adapter()
    titles = await asyncio.to_thread(adapter.list_windows)
    return {"windows": titles}


async def _handle_list_capabilities(params: dict[str, Any]) -> dict[str, Any]:
    language = params.get("language", "ru")
    message = CAPABILITIES_MESSAGES.get(language, CAPABILITIES_MESSAGES["ru"])
    return {"message": message}


async def _handle_focus_window(params: dict[str, Any]) -> dict[str, Any]:
    title = params.get("title")
    if not title:
        raise ValueError("Не указан заголовок окна.")
    adapter = get_os_adapter()
    focused = await asyncio.to_thread(adapter.focus_window, title)
    if not focused:
        raise UserFacingError(t(msg.WINDOW_NOT_FOUND, name=title))
    return {"title": title}


def _parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("true", "1", "yes", "да")


async def _handle_set_volume(params: dict[str, Any]) -> dict[str, Any]:
    percent = params.get("percent")
    if percent is None:
        raise ValueError("Не указан уровень громкости.")
    adapter = get_os_adapter()
    await asyncio.to_thread(adapter.set_volume, int(percent))
    return {"percent": int(percent), "message": t(msg.VOLUME_SET, percent=int(percent))}


async def _handle_change_volume(params: dict[str, Any]) -> dict[str, Any]:
    delta_percent = params.get("delta_percent")
    if delta_percent is None:
        raise ValueError("Не указано изменение громкости.")
    adapter = get_os_adapter()
    await asyncio.to_thread(adapter.change_volume, int(delta_percent))
    new_level = await asyncio.to_thread(adapter.get_volume)
    return {"percent": new_level, "message": t(msg.VOLUME_CHANGED, percent=new_level)}


async def _handle_get_volume(_params: dict[str, Any]) -> dict[str, Any]:
    adapter = get_os_adapter()
    percent = await asyncio.to_thread(adapter.get_volume)
    return {"percent": percent, "message": t(msg.VOLUME_CURRENT, percent=percent)}


async def _handle_set_brightness(params: dict[str, Any]) -> dict[str, Any]:
    percent = params.get("percent")
    if percent is None:
        raise ValueError("Не указан уровень яркости.")
    adapter = get_os_adapter()
    await asyncio.to_thread(adapter.set_brightness, int(percent))
    new_level = await asyncio.to_thread(adapter.get_brightness)
    return {"percent": new_level, "message": t(msg.BRIGHTNESS_SET, percent=new_level)}


async def _handle_change_brightness(params: dict[str, Any]) -> dict[str, Any]:
    delta_percent = params.get("delta_percent")
    if delta_percent is None:
        raise ValueError("Не указано изменение яркости.")
    adapter = get_os_adapter()
    await asyncio.to_thread(adapter.change_brightness, int(delta_percent))
    new_level = await asyncio.to_thread(adapter.get_brightness)
    return {"percent": new_level, "message": t(msg.BRIGHTNESS_CHANGED, percent=new_level)}


async def _handle_get_brightness(_params: dict[str, Any]) -> dict[str, Any]:
    adapter = get_os_adapter()
    percent = await asyncio.to_thread(adapter.get_brightness)
    return {"percent": percent, "message": t(msg.BRIGHTNESS_CURRENT, percent=percent)}


async def _handle_set_assistant_volume(params: dict[str, Any]) -> dict[str, Any]:
    from core.voice import tts

    percent = params.get("percent")
    if percent is None:
        raise ValueError("Не указан уровень громкости.")
    tts.set_assistant_volume(int(percent))
    new_level = tts.get_assistant_volume()
    return {"percent": new_level, "message": t(msg.ASSISTANT_VOLUME_SET, percent=new_level)}


async def _handle_change_assistant_volume(params: dict[str, Any]) -> dict[str, Any]:
    from core.voice import tts

    delta_percent = params.get("delta_percent")
    if delta_percent is None:
        raise ValueError("Не указано изменение громкости.")
    new_level = tts.get_assistant_volume() + int(delta_percent)
    tts.set_assistant_volume(new_level)
    new_level = tts.get_assistant_volume()
    return {"percent": new_level, "message": t(msg.ASSISTANT_VOLUME_CHANGED, percent=new_level)}


async def _handle_get_assistant_volume(_params: dict[str, Any]) -> dict[str, Any]:
    from core.voice import tts

    percent = tts.get_assistant_volume()
    return {"percent": percent, "message": t(msg.ASSISTANT_VOLUME_CURRENT, percent=percent)}


async def _handle_mute(_params: dict[str, Any]) -> dict[str, Any]:
    adapter = get_os_adapter()
    await asyncio.to_thread(adapter.mute)
    return {"muted": True, "message": t(msg.SOUND_OFF)}


async def _handle_unmute(_params: dict[str, Any]) -> dict[str, Any]:
    adapter = get_os_adapter()
    await asyncio.to_thread(adapter.unmute)
    return {"muted": False, "message": t(msg.SOUND_ON)}


async def _handle_toggle_mute(_params: dict[str, Any]) -> dict[str, Any]:
    adapter = get_os_adapter()
    muted = await asyncio.to_thread(adapter.toggle_mute)
    return {"muted": muted, "message": t(msg.SOUND_OFF if muted else msg.SOUND_ON)}


async def _handle_minimize_window(params: dict[str, Any]) -> dict[str, Any]:
    app_name = params.get("app_name") or None
    adapter = get_os_adapter()
    ok = await asyncio.to_thread(adapter.hide_window, app_name)
    if not ok:
        raise UserFacingError(t(msg.WINDOW_NOT_FOUND, name=app_name) if app_name else t(msg.NO_ACTIVE_WINDOW))
    message = t(msg.NAMED_WINDOW_MINIMIZED, name=app_name) if app_name else t(msg.WINDOW_MINIMIZED)
    return {"app_name": app_name, "message": message}


async def _handle_close_os_window(params: dict[str, Any]) -> dict[str, Any]:
    app_name = params.get("app_name") or None
    adapter = get_os_adapter()
    ok = await asyncio.to_thread(adapter.close_window, app_name)
    if not ok:
        raise UserFacingError(t(msg.WINDOW_NOT_FOUND, name=app_name) if app_name else t(msg.NO_ACTIVE_WINDOW))
    return {"app_name": app_name}


async def _handle_close_browser_tab(_params: dict[str, Any]) -> dict[str, Any]:
    adapter = get_os_adapter()
    await asyncio.to_thread(adapter.close_tab)
    return {}


async def _handle_create_folder(params: dict[str, Any]) -> dict[str, Any]:
    path = params.get("path")
    if not path:
        raise ValueError("Не указан путь к папке.")
    adapter = get_os_adapter()
    result = await asyncio.to_thread(adapter.create_folder, path)
    result.setdefault("message", t(msg.FOLDER_CREATED, path=path))
    return result


async def _handle_move_folder(params: dict[str, Any]) -> dict[str, Any]:
    source = params.get("source")
    destination = params.get("destination")
    if not source or not destination:
        raise ValueError("Не указаны источник и назначение.")
    adapter = get_os_adapter()
    result = await asyncio.to_thread(adapter.move_folder, source, destination)
    result.setdefault("message", t(msg.FOLDER_MOVED, source=source, destination=destination))
    return result


def _is_absolute_path(path: str) -> bool:
    expanded = os.path.expanduser(path.strip())
    return PurePosixPath(expanded).is_absolute() or PureWindowsPath(expanded).is_absolute()


async def _handle_delete_folder(params: dict[str, Any]) -> dict[str, Any]:
    path = params.get("path")
    if not path:
        raise ValueError("Не указан путь к папке.")
    if not _is_absolute_path(str(path)):
        raise UserFacingError(t(msg.FOLDER_PATH_NOT_ABSOLUTE, path=path))
    force_admin = _parse_bool(params.get("force_admin", False))
    adapter = get_os_adapter()
    result = await asyncio.to_thread(adapter.delete_folder, path, force_admin)
    result["message"] = t(msg.FOLDER_DELETED, path=path)
    return result


async def _handle_switch_keyboard_layout(params: dict[str, Any]) -> dict[str, Any]:
    language_code = params.get("language_code")
    if not language_code:
        raise ValueError("Не указан код языка.")
    adapter = get_os_adapter()
    result = await asyncio.to_thread(adapter.switch_keyboard_layout, language_code)
    result.setdefault("message", t(msg.LAYOUT_SWITCHED, code=language_code))
    return result


async def _handle_change_system_locale(params: dict[str, Any]) -> dict[str, Any]:
    language_code = params.get("language_code")
    if not language_code:
        raise ValueError("Не указан код языка.")
    adapter = get_os_adapter()
    return await asyncio.to_thread(adapter.change_system_locale, language_code)


async def _handle_get_battery_status(_params: dict[str, Any]) -> dict[str, Any]:
    adapter = get_os_adapter()
    status = await asyncio.to_thread(adapter.get_battery_status)
    if status.get("percent") is None:
        status["message"] = status.get("message", t(msg.NO_BATTERY))
    else:
        level = msg.BATTERY_CHARGING if status.get("is_charging") else msg.BATTERY_LEVEL
        status["message"] = t(level, percent=status["percent"])
    return status


async def _handle_check_system_updates(_params: dict[str, Any]) -> dict[str, Any]:
    adapter = get_os_adapter()
    result = await asyncio.to_thread(adapter.check_system_updates)
    result.setdefault("message", result.get("details", ""))
    return result


def build_dispatcher(confirmation_ttl_seconds: int = 60) -> CommandDispatcher:
    dispatcher = CommandDispatcher(confirmation_ttl_seconds=confirmation_ttl_seconds)
    dispatcher.register(
        "open_app",
        _handle_open_app,
        dangerous=False,
        description="Open an application or file by name/path (target).",
    )
    dispatcher.register(
        "close_app",
        _handle_close_app,
        dangerous=False,
        description="Close a running application by (partial) window title match (target).",
    )
    dispatcher.register(
        "shutdown",
        _handle_shutdown,
        dangerous=True,
        description="Shut down the computer.",
    )
    dispatcher.register(
        "restart",
        _handle_restart,
        dangerous=True,
        description="Restart the computer.",
    )
    dispatcher.register(
        "lock_screen",
        _handle_lock_screen,
        dangerous=False,
        description="Lock the desktop session (password required to return) — nothing is closed.",
    )
    dispatcher.register(
        "suspend",
        _handle_suspend,
        dangerous=False,
        description="Put the machine to sleep (suspend-to-RAM); running work resumes on wake.",
    )
    dispatcher.register(
        "set_power_profile",
        _handle_set_power_profile,
        dangerous=False,
        description=(
            "Switch the laptop power profile (mode: power-saver/balanced/performance, Russian synonyms accepted)."
        ),
    )
    dispatcher.register(
        "get_power_profile",
        _handle_get_power_profile,
        dangerous=False,
        description="Report the active laptop power profile.",
    )
    dispatcher.register(
        "click",
        _handle_click,
        dangerous=False,
        description="Click at screen coordinates (x, y, button).",
    )
    dispatcher.register(
        "move_mouse",
        _handle_move_mouse,
        dangerous=False,
        description="Move the mouse cursor to screen coordinates (x, y).",
    )
    dispatcher.register(
        "type_text",
        _handle_type_text,
        dangerous=False,
        description="Type text at the current cursor focus (text).",
    )
    dispatcher.register(
        "press_key",
        _handle_press_key,
        dangerous=False,
        description="Press a single keyboard key (key).",
    )
    dispatcher.register(
        "list_windows",
        _handle_list_windows,
        dangerous=False,
        description="List titles of open windows.",
    )
    dispatcher.register(
        "focus_window",
        _handle_focus_window,
        dangerous=False,
        description="Focus a window by (partial) title match (title).",
    )
    dispatcher.register(
        "list_capabilities",
        _handle_list_capabilities,
        dangerous=False,
        description="Describe what this assistant can do, as a human-readable summary (optional language).",
    )
    dispatcher.register(
        "set_volume",
        _handle_set_volume,
        dangerous=False,
        description="Set system volume to an exact level (percent, 0-100).",
    )
    dispatcher.register(
        "change_volume",
        _handle_change_volume,
        dangerous=False,
        description="Change system volume relative to its current level (delta_percent, can be negative).",
    )
    dispatcher.register(
        "get_volume",
        _handle_get_volume,
        dangerous=False,
        description="Report the current system volume level.",
    )
    dispatcher.register(
        "set_brightness",
        _handle_set_brightness,
        dangerous=False,
        description="Set the primary display brightness to an exact level (percent, 0-100).",
    )
    dispatcher.register(
        "change_brightness",
        _handle_change_brightness,
        dangerous=False,
        description="Change display brightness relative to its current level (delta_percent, can be negative).",
    )
    dispatcher.register(
        "get_brightness",
        _handle_get_brightness,
        dangerous=False,
        description="Report the current display brightness level.",
    )
    dispatcher.register(
        "set_assistant_volume",
        _handle_set_assistant_volume,
        dangerous=False,
        description=(
            "Set the assistant's own voice (TTS) output volume to an exact level (percent, 0-100) — "
            "distinct from the system/OS volume set_volume controls."
        ),
    )
    dispatcher.register(
        "change_assistant_volume",
        _handle_change_assistant_volume,
        dangerous=False,
        description=(
            "Change the assistant's own voice (TTS) output volume relative to its current level "
            "(delta_percent, can be negative) — distinct from the system/OS volume change_volume controls."
        ),
    )
    dispatcher.register(
        "get_assistant_volume",
        _handle_get_assistant_volume,
        dangerous=False,
        description="Report the assistant's own voice (TTS) output volume level.",
    )
    dispatcher.register("mute", _handle_mute, dangerous=False, description="Mute system audio.")
    dispatcher.register("unmute", _handle_unmute, dangerous=False, description="Unmute system audio.")
    dispatcher.register(
        "toggle_mute", _handle_toggle_mute, dangerous=False, description="Toggle system audio mute on/off."
    )
    dispatcher.register(
        "minimize_window",
        _handle_minimize_window,
        dangerous=False,
        description="Minimize the active window, or a specific app's window (optional app_name).",
    )
    dispatcher.register(
        "close_os_window",
        _handle_close_os_window,
        dangerous=False,
        description=(
            "Gracefully close the active window, or a specific app's window (optional app_name) — "
            "not the assistant's own UI window (see show_window/hide_window for that)."
        ),
    )
    dispatcher.register(
        "close_browser_tab",
        _handle_close_browser_tab,
        dangerous=False,
        description="Close the current browser tab (sends Ctrl+W to whatever has focus).",
    )
    dispatcher.register(
        "create_folder",
        _handle_create_folder,
        dangerous=False,
        description="Create a folder at the given path (path).",
    )
    dispatcher.register(
        "move_folder",
        _handle_move_folder,
        dangerous=False,
        description="Move a file or folder from source to destination (source, destination).",
    )
    dispatcher.register(
        "delete_folder",
        _handle_delete_folder,
        dangerous=True,
        description=(
            "Permanently delete a folder or file and everything in it (path, optional force_admin). "
            "Irreversible — always requires spoken confirmation before running."
        ),
    )
    dispatcher.register(
        "switch_keyboard_layout",
        _handle_switch_keyboard_layout,
        dangerous=True,
        description="Switch the active keyboard input layout (language_code: ru/uk/en).",
    )
    dispatcher.register(
        "change_system_locale",
        _handle_change_system_locale,
        dangerous=True,
        description=(
            "Change the whole system locale (language_code: ru/uk/en) — heavier than "
            "switch_keyboard_layout, needs elevated privileges and a logout/restart to fully apply."
        ),
    )
    dispatcher.register(
        "get_battery_status",
        _handle_get_battery_status,
        dangerous=False,
        description="Report battery charge percent, charging state, and estimated time remaining.",
    )
    dispatcher.register(
        "check_system_updates",
        _handle_check_system_updates,
        dangerous=False,
        description="Check (never install) whether OS updates are available and how many.",
    )
    return dispatcher
