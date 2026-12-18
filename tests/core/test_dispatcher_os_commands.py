from __future__ import annotations

import asyncio
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

import core.dispatcher as dispatcher_module
import modules.app_catalog.catalog as catalog_module
from core.errors import UserFacingError
from core.models import GENERIC_FAILED_MESSAGE, CommandStatus


class _FakeAdapter:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...]]] = []
        self.open_result: bool = True
        self.close_result: bool = True
        self.create_result: dict[str, Any] = {"path": "/tmp/x", "created": True}
        self.delete_error: Exception | None = None

    def open_application(self, target: str, argv: Sequence[str] | None = None) -> bool:
        if argv is None:
            self.calls.append(("open_application", (target,)))
        else:
            self.calls.append(("open_application", (target, tuple(argv))))
        return self.open_result

    def close_application(self, target: str) -> bool:
        self.calls.append(("close_application", (target,)))
        return self.close_result

    def create_folder(self, path: str) -> dict[str, Any]:
        self.calls.append(("create_folder", (path,)))
        return dict(self.create_result)

    def move_folder(self, source: str, destination: str) -> dict[str, Any]:
        self.calls.append(("move_folder", (source, destination)))
        return {"source": source, "destination": destination}

    def delete_folder(self, path: str, force_admin: bool = False) -> dict[str, Any]:
        self.calls.append(("delete_folder", (path, force_admin)))
        if self.delete_error is not None:
            raise self.delete_error
        return {"path": path, "deleted": True, "used_elevation": force_admin}

    def type_text(self, text: str) -> None:
        self.calls.append(("type_text", (text,)))

    def press_key(self, key: str) -> None:
        self.calls.append(("press_key", (key,)))

    def click(self, x: int, y: int, button: str = "left") -> None:
        self.calls.append(("click", (x, y, button)))

    def move_mouse(self, x: int, y: int) -> None:
        self.calls.append(("move_mouse", (x, y)))


@pytest.fixture
def adapter(monkeypatch: pytest.MonkeyPatch) -> _FakeAdapter:
    fake = _FakeAdapter()
    monkeypatch.setattr(dispatcher_module, "get_os_adapter", lambda: fake)
    monkeypatch.setattr(catalog_module, "find_launch_argv", lambda target: None)
    return fake


def _run(coro: Any) -> Any:
    return asyncio.run(coro)


def test_create_folder_calls_adapter_and_fills_default_message(adapter: _FakeAdapter) -> None:
    result = _run(dispatcher_module._handle_create_folder({"path": "~/Новая"}))

    assert adapter.calls == [("create_folder", ("~/Новая",))]
    assert result["message"] == "Папка ~/Новая создана."


def test_create_folder_keeps_adapter_message_for_existing_folder(adapter: _FakeAdapter) -> None:
    adapter.create_result = {"path": "/a", "created": False, "message": "Папка уже существует: /a"}

    result = _run(dispatcher_module._handle_create_folder({"path": "/a"}))

    assert result["message"] == "Папка уже существует: /a"
    assert result["created"] is False


def test_create_folder_without_path_raises_before_touching_adapter(adapter: _FakeAdapter) -> None:
    with pytest.raises(ValueError, match="Не указан путь"):
        _run(dispatcher_module._handle_create_folder({}))
    assert adapter.calls == []


def test_move_folder_passes_source_and_destination(adapter: _FakeAdapter) -> None:
    result = _run(dispatcher_module._handle_move_folder({"source": "/a", "destination": "/b"}))

    assert adapter.calls == [("move_folder", ("/a", "/b"))]
    assert result["message"] == "Папка перемещена: /a → /b."


@pytest.mark.parametrize("params", [{}, {"source": "/a"}, {"destination": "/b"}, {"source": "", "destination": "/b"}])
def test_move_folder_requires_both_paths(adapter: _FakeAdapter, params: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="источник и назначение"):
        _run(dispatcher_module._handle_move_folder(params))
    assert adapter.calls == []


def test_delete_folder_defaults_force_admin_to_false(adapter: _FakeAdapter) -> None:
    result = _run(dispatcher_module._handle_delete_folder({"path": "/tmp/old"}))

    assert adapter.calls == [("delete_folder", ("/tmp/old", False))]
    assert result["message"] == "Папка /tmp/old удалена."


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (True, True),
        ("true", True),
        ("1", True),
        ("да", True),
        ("YES", True),
        (False, False),
        ("нет", False),
        ("0", False),
    ],
)
def test_delete_folder_parses_force_admin(adapter: _FakeAdapter, raw: Any, expected: bool) -> None:
    _run(dispatcher_module._handle_delete_folder({"path": "/p", "force_admin": raw}))

    assert adapter.calls == [("delete_folder", ("/p", expected))]


def test_delete_folder_without_path_raises(adapter: _FakeAdapter) -> None:
    with pytest.raises(ValueError, match="Не указан путь"):
        _run(dispatcher_module._handle_delete_folder({"path": ""}))
    assert adapter.calls == []


def test_delete_folder_is_dangerous_and_waits_for_confirmation(adapter: _FakeAdapter) -> None:
    dispatcher = dispatcher_module.build_dispatcher()

    response = _run(dispatcher.dispatch("delete_folder", {"path": "/"}))

    assert response.status == CommandStatus.CONFIRMATION_REQUIRED
    assert response.token
    assert adapter.calls == []


def test_delete_folder_declined_confirmation_never_reaches_adapter(adapter: _FakeAdapter) -> None:
    dispatcher = dispatcher_module.build_dispatcher()
    pending = _run(dispatcher.dispatch("delete_folder", {"path": str(Path.home())}))

    response = _run(dispatcher.confirm(pending.token, approved=False))

    assert response.status == CommandStatus.CANCELLED
    assert adapter.calls == []


def test_delete_folder_approved_confirmation_runs_once(adapter: _FakeAdapter) -> None:
    dispatcher = dispatcher_module.build_dispatcher()
    pending = _run(dispatcher.dispatch("delete_folder", {"path": "/tmp/x", "force_admin": "true"}))

    first = _run(dispatcher.confirm(pending.token, approved=True))
    replay = _run(dispatcher.confirm(pending.token, approved=True))

    assert first.status == CommandStatus.EXECUTED
    assert replay.status == CommandStatus.FAILED
    assert adapter.calls == [("delete_folder", ("/tmp/x", True))]


def test_delete_folder_permission_error_becomes_generic_failure(adapter: _FakeAdapter) -> None:
    adapter.delete_error = PermissionError("Permission denied: '/root'")
    dispatcher = dispatcher_module.build_dispatcher()
    pending = _run(dispatcher.dispatch("delete_folder", {"path": "/root"}))

    response = _run(dispatcher.confirm(pending.token, approved=True))

    assert response.status == CommandStatus.FAILED
    assert response.message == GENERIC_FAILED_MESSAGE


def test_delete_folder_elevation_runtime_error_is_shown_verbatim(adapter: _FakeAdapter) -> None:
    adapter.delete_error = RuntimeError("Elevated deletion requires pkexec or sudo, neither is available.")
    dispatcher = dispatcher_module.build_dispatcher()
    pending = _run(dispatcher.dispatch("delete_folder", {"path": "/root", "force_admin": True}))

    response = _run(dispatcher.confirm(pending.token, approved=True))

    assert response.status == CommandStatus.FAILED
    assert "pkexec or sudo" in response.message


def test_create_and_move_folder_are_not_dangerous() -> None:
    commands = {c.name: c for c in dispatcher_module.build_dispatcher().list_commands()}

    assert commands["create_folder"].dangerous is False
    assert commands["move_folder"].dangerous is False
    assert commands["delete_folder"].dangerous is True


def test_open_app_success_returns_target(adapter: _FakeAdapter) -> None:
    result = _run(dispatcher_module._handle_open_app({"target": "firefox"}))

    assert result == {"target": "firefox"}
    assert adapter.calls == [("open_application", ("firefox",))]


def test_open_app_passes_catalog_argv_explicitly(adapter: _FakeAdapter, monkeypatch: pytest.MonkeyPatch) -> None:
    argv = ("flatpak", "run", "org.telegram.desktop")
    monkeypatch.setattr(
        catalog_module,
        "find_launch_argv",
        lambda target: argv if target == "flatpak run org.telegram.desktop" else None,
    )

    _run(dispatcher_module._handle_open_app({"target": "flatpak run org.telegram.desktop"}))
    _run(dispatcher_module._handle_open_app({"target": "bash -c 'id'"}))

    assert adapter.calls == [
        ("open_application", ("flatpak run org.telegram.desktop", argv)),
        ("open_application", ("bash -c 'id'",)),
    ]


def test_open_app_failure_explains_itself(adapter: _FakeAdapter) -> None:
    adapter.open_result = False

    with pytest.raises(UserFacingError, match="Не удалось открыть «телеграм»"):
        _run(dispatcher_module._handle_open_app({"target": "телеграм"}))


def test_open_app_without_target_raises(adapter: _FakeAdapter) -> None:
    with pytest.raises(ValueError, match="что открыть"):
        _run(dispatcher_module._handle_open_app({}))
    assert adapter.calls == []


def test_close_app_success_and_failure(adapter: _FakeAdapter) -> None:
    assert _run(dispatcher_module._handle_close_app({"target": "Telegram"})) == {"target": "Telegram"}

    adapter.close_result = False
    with pytest.raises(UserFacingError, match="Не нашлось открытого приложения"):
        _run(dispatcher_module._handle_close_app({"target": "Nothing"}))


def test_close_app_without_target_raises(adapter: _FakeAdapter) -> None:
    with pytest.raises(ValueError, match="что закрыть"):
        _run(dispatcher_module._handle_close_app({"target": ""}))
    assert adapter.calls == []


def test_open_app_failure_through_dispatcher_is_failed_response(adapter: _FakeAdapter) -> None:
    adapter.open_result = False
    dispatcher = dispatcher_module.build_dispatcher()

    response = _run(dispatcher.dispatch("open_app", {"target": "nope"}))

    assert response.status == CommandStatus.FAILED
    assert response.message == "Не удалось открыть «nope»."


def test_type_text_forwards_text(adapter: _FakeAdapter) -> None:
    result = _run(dispatcher_module._handle_type_text({"text": "привет; rm -rf /"}))

    assert adapter.calls == [("type_text", ("привет; rm -rf /",))]
    assert result == {"text": "привет; rm -rf /"}


def test_type_text_without_text_raises(adapter: _FakeAdapter) -> None:
    with pytest.raises(ValueError, match="текст"):
        _run(dispatcher_module._handle_type_text({"text": ""}))
    assert adapter.calls == []


def test_press_key_forwards_key(adapter: _FakeAdapter) -> None:
    assert _run(dispatcher_module._handle_press_key({"key": "enter"})) == {"key": "enter"}
    assert adapter.calls == [("press_key", ("enter",))]


def test_press_key_without_key_raises(adapter: _FakeAdapter) -> None:
    with pytest.raises(ValueError, match="клавиша"):
        _run(dispatcher_module._handle_press_key({}))
    assert adapter.calls == []


def test_click_casts_coordinates_and_defaults_to_left_button(adapter: _FakeAdapter) -> None:
    result = _run(dispatcher_module._handle_click({"x": "10", "y": 20.7}))

    assert adapter.calls == [("click", (10, 20, "left"))]
    assert result["button"] == "left"


def test_click_passes_explicit_button(adapter: _FakeAdapter) -> None:
    _run(dispatcher_module._handle_click({"x": 1, "y": 2, "button": "right"}))

    assert adapter.calls == [("click", (1, 2, "right"))]


@pytest.mark.parametrize("params", [{}, {"x": 1}, {"y": 1}, {"x": None, "y": 2}])
def test_click_requires_both_coordinates(adapter: _FakeAdapter, params: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="координаты"):
        _run(dispatcher_module._handle_click(params))
    assert adapter.calls == []


def test_click_zero_coordinates_are_valid(adapter: _FakeAdapter) -> None:
    _run(dispatcher_module._handle_click({"x": 0, "y": 0}))

    assert adapter.calls == [("click", (0, 0, "left"))]


def test_move_mouse_requires_coordinates_and_forwards_ints(adapter: _FakeAdapter) -> None:
    with pytest.raises(ValueError):
        _run(dispatcher_module._handle_move_mouse({"x": 5}))

    _run(dispatcher_module._handle_move_mouse({"x": "5", "y": "6"}))
    assert adapter.calls == [("move_mouse", (5, 6))]


@pytest.mark.parametrize(
    "target",
    [
        "poweroff",
        "reboot",
        "/usr/sbin/shutdown -h now",
        "systemctl poweroff",
        "SHUTDOWN.EXE /s",
        "C:\\Windows\\System32\\shutdown.exe",
    ],
)
def test_open_app_refuses_power_executables(adapter: _FakeAdapter, target: str) -> None:
    with pytest.raises(ValueError, match="выключи компьютер"):
        _run(dispatcher_module._handle_open_app({"target": target}))

    assert adapter.calls == []


def test_open_app_refuses_catalog_entry_pointing_to_power_executable(
    adapter: _FakeAdapter, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(catalog_module, "find_launch_argv", lambda target: ("/usr/bin/systemctl", "reboot"))

    with pytest.raises(ValueError, match="выключи компьютер"):
        _run(dispatcher_module._handle_open_app({"target": "перезапуск"}))

    assert adapter.calls == []


@pytest.mark.parametrize("path", ["Загрузки", "docs/old", "./tmp", "../secret", "old"])
def test_delete_folder_refuses_relative_path(adapter: _FakeAdapter, path: str) -> None:
    with pytest.raises(ValueError, match="полный путь"):
        _run(dispatcher_module._handle_delete_folder({"path": path}))

    assert adapter.calls == []


@pytest.mark.parametrize("path", ["~/old", "/tmp/old", "C:\\Users\\me\\old"])
def test_delete_folder_accepts_absolute_or_home_path(adapter: _FakeAdapter, path: str) -> None:
    _run(dispatcher_module._handle_delete_folder({"path": path}))

    assert adapter.calls == [("delete_folder", (path, False))]
