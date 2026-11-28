from __future__ import annotations

import json
import shutil
import subprocess
import sys
import types
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from core.os_adapter import base as base_module
from core.os_adapter import windows as windows_module
from core.os_adapter.windows import WindowsAdapter


class _RunRecorder:
    def __init__(self, responder: Callable[[list[str]], Any] | None = None) -> None:
        self.calls: list[list[str]] = []
        self.kwargs: list[dict[str, Any]] = []
        self._responder = responder

    def __call__(self, args: list[str], **kwargs: Any) -> Any:
        self.calls.append(list(args))
        self.kwargs.append(kwargs)
        if self._responder is not None:
            return self._responder(list(args))
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")


class _FakeWindow:
    def __init__(self, title: str, minimized: bool = False) -> None:
        self.title = title
        self.isMinimized = minimized
        self.left, self.top, self.width, self.height = 1, 2, 300, 200
        self.events: list[str] = []

    def close(self) -> None:
        self.events.append("close")

    def minimize(self) -> None:
        self.events.append("minimize")

    def restore(self) -> None:
        self.events.append("restore")

    def activate(self) -> None:
        self.events.append("activate")


class _FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture
def recorder(monkeypatch: pytest.MonkeyPatch) -> _RunRecorder:
    fake = _RunRecorder()
    monkeypatch.setattr(windows_module.subprocess, "run", fake)
    return fake


@pytest.fixture
def audit_log(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "audit.log"
    monkeypatch.setattr(base_module, "_AUDIT_LOG_PATH", path)
    return path


@pytest.fixture
def windll(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    fake = MagicMock()
    monkeypatch.setattr(windows_module.ctypes, "windll", fake, raising=False)
    return fake


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> _FakeClock:
    fake = _FakeClock()
    monkeypatch.setattr(windows_module, "time", fake)
    return fake


def _install_pygetwindow(
    monkeypatch: pytest.MonkeyPatch, windows: list[_FakeWindow], active: _FakeWindow | None = None
) -> None:
    module = types.ModuleType("pygetwindow")
    module.getWindowsWithTitle = lambda title: [w for w in windows if title.lower() in w.title.lower()]
    module.getAllTitles = lambda: [w.title for w in windows] + [""]
    module.getActiveWindow = lambda: active
    monkeypatch.setitem(sys.modules, "pygetwindow", module)


def _audit_entries(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _install_popen(monkeypatch: pytest.MonkeyPatch, process: MagicMock) -> list[tuple[list[str], dict[str, Any]]]:
    launched: list[tuple[list[str], dict[str, Any]]] = []

    def _popen(argv: list[str], **kwargs: Any) -> MagicMock:
        launched.append((list(argv), kwargs))
        return process

    monkeypatch.setattr(windows_module.subprocess, "Popen", _popen)
    return launched


def _install_startfile(monkeypatch: pytest.MonkeyPatch, error: OSError | None = None) -> list[str]:
    opened: list[str] = []

    def _startfile(target: str) -> None:
        opened.append(target)
        if error is not None:
            raise error

    monkeypatch.setattr(windows_module.os, "startfile", _startfile, raising=False)
    return opened


def _forbid_popen(monkeypatch: pytest.MonkeyPatch) -> None:
    def _popen(*_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("Popen must not be used for a plain target")

    monkeypatch.setattr(windows_module.subprocess, "Popen", _popen)


def test_open_application_with_ampersand_never_goes_through_cmd(monkeypatch: pytest.MonkeyPatch) -> None:
    _forbid_popen(monkeypatch)
    opened = _install_startfile(monkeypatch)

    assert WindowsAdapter().open_application("https://x/?a=1&calc") is True
    assert WindowsAdapter().open_application("notepad & calc") is True
    assert opened == ["https://x/?a=1&calc", "notepad & calc"]


@pytest.mark.parametrize(
    "target",
    ["https://example.com", r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs\App.lnk", "steam://rungameid/70"],
)
def test_open_application_opens_plain_targets_with_startfile(monkeypatch: pytest.MonkeyPatch, target: str) -> None:
    _forbid_popen(monkeypatch)
    opened = _install_startfile(monkeypatch)

    assert WindowsAdapter().open_application(target) is True
    assert opened == [target]


def test_open_application_startfile_oserror_returns_false(monkeypatch: pytest.MonkeyPatch) -> None:
    _forbid_popen(monkeypatch)
    _install_startfile(monkeypatch, OSError("no association"))

    assert WindowsAdapter().open_application("unknown://thing") is False


def test_open_application_explicit_argv_uses_popen_without_shell(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_startfile(monkeypatch, OSError("must not be called"))
    process = MagicMock()
    process.wait.side_effect = subprocess.TimeoutExpired(cmd="app", timeout=0.6)
    launched = _install_popen(monkeypatch, process)

    assert WindowsAdapter().open_application("App", ("C:/Apps/app.exe", "--flag")) is True
    assert launched == [(["C:/Apps/app.exe", "--flag"], {"shell": False})]


@pytest.mark.parametrize(("code", "expected"), [(0, True), (1, False)])
def test_open_application_explicit_argv_maps_quick_exit_code(
    monkeypatch: pytest.MonkeyPatch, code: int, expected: bool
) -> None:
    process = MagicMock()
    process.wait.return_value = code
    _install_popen(monkeypatch, process)

    assert WindowsAdapter().open_application("App", ["C:/Apps/app.exe"]) is expected


def test_open_application_explicit_argv_popen_oserror_returns_false(monkeypatch: pytest.MonkeyPatch) -> None:
    def _raise(*_args: Any, **_kwargs: Any) -> None:
        raise OSError("no exe")

    monkeypatch.setattr(windows_module.subprocess, "Popen", _raise)

    assert WindowsAdapter().open_application("x", ["C:/Apps/missing.exe"]) is False


def test_close_application_closes_first_matching_window(monkeypatch: pytest.MonkeyPatch) -> None:
    first, second = _FakeWindow("Telegram Desktop"), _FakeWindow("Telegram (2)")
    _install_pygetwindow(monkeypatch, [first, second])

    assert WindowsAdapter().close_application("telegram") is True
    assert first.events == ["close"]
    assert second.events == []


def test_close_application_without_match_returns_false(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_pygetwindow(monkeypatch, [_FakeWindow("Notepad")])

    assert WindowsAdapter().close_application("Telegram") is False


def test_list_windows_drops_empty_titles(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_pygetwindow(monkeypatch, [_FakeWindow("A"), _FakeWindow("B")])

    assert WindowsAdapter().list_windows() == ["A", "B"]


def test_focus_window_restores_minimized_then_activates(monkeypatch: pytest.MonkeyPatch) -> None:
    window = _FakeWindow("Notepad", minimized=True)
    _install_pygetwindow(monkeypatch, [window])

    assert WindowsAdapter().focus_window("note") is True
    assert window.events == ["restore", "activate"]


def test_focus_window_without_match_returns_false(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_pygetwindow(monkeypatch, [])

    assert WindowsAdapter().focus_window("x") is False


def test_get_active_window_builds_bbox(monkeypatch: pytest.MonkeyPatch) -> None:
    window = _FakeWindow("Editor")
    _install_pygetwindow(monkeypatch, [window], active=window)

    active = WindowsAdapter().get_active_window()

    assert active is not None
    assert active.title == "Editor"
    assert active.pid is None
    assert active.bbox == (1, 2, 300, 200)


def test_get_active_window_none(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_pygetwindow(monkeypatch, [], active=None)

    assert WindowsAdapter().get_active_window() is None


@pytest.mark.parametrize(
    ("app_name", "method", "event"), [("Edit", "hide_window", "minimize"), (None, "close_window", "close")]
)
def test_hide_and_close_window_resolve_by_name_or_active(
    monkeypatch: pytest.MonkeyPatch, app_name: str | None, method: str, event: str
) -> None:
    window = _FakeWindow("Editor")
    _install_pygetwindow(monkeypatch, [window], active=window)

    assert getattr(WindowsAdapter(), method)(app_name) is True
    assert window.events == [event]


def test_hide_window_without_any_window_returns_false(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_pygetwindow(monkeypatch, [], active=None)

    assert WindowsAdapter().hide_window(None) is False
    assert WindowsAdapter().close_window("Missing") is False


@pytest.mark.parametrize(("method", "flag"), [("shutdown", "/s"), ("restart", "/r")])
def test_power_actions_call_shutdown_exe(recorder: _RunRecorder, method: str, flag: str) -> None:
    getattr(WindowsAdapter(), method)()

    assert recorder.calls == [["shutdown", flag, "/t", "0"]]
    assert recorder.kwargs[0]["check"] is True


class _FakeVolume:
    def __init__(self, level: float = 0.5, muted: int = 0) -> None:
        self.level = level
        self.muted = muted

    def SetMasterVolumeLevelScalar(self, value: float, _ctx: Any) -> None:
        self.level = value

    def GetMasterVolumeLevelScalar(self) -> float:
        return self.level

    def SetMute(self, value: int, _ctx: Any) -> None:
        self.muted = value

    def GetMute(self) -> int:
        return self.muted


@pytest.fixture
def volume(monkeypatch: pytest.MonkeyPatch) -> _FakeVolume:
    fake = _FakeVolume()
    monkeypatch.setattr(WindowsAdapter, "_volume_interface", staticmethod(lambda: fake))
    return fake


@pytest.mark.parametrize(("requested", "scalar"), [(30, 0.3), (150, 1.0), (-5, 0.0)])
def test_set_volume_clamps_and_scales(volume: _FakeVolume, requested: int, scalar: float) -> None:
    WindowsAdapter().set_volume(requested)

    assert volume.level == pytest.approx(scalar)


def test_get_and_change_volume(volume: _FakeVolume) -> None:
    volume.level = 0.456
    adapter = WindowsAdapter()

    assert adapter.get_volume() == 46
    adapter.change_volume(10)
    assert volume.level == pytest.approx(0.56)


def test_mute_unmute_and_toggle(volume: _FakeVolume) -> None:
    adapter = WindowsAdapter()

    adapter.mute()
    assert volume.muted == 1
    adapter.unmute()
    assert volume.muted == 0
    assert adapter.toggle_mute() is True
    assert volume.muted == 1
    assert adapter.toggle_mute() is False


def test_volume_interface_without_pycaw_raises_install_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "comtypes", None)
    monkeypatch.setitem(sys.modules, "pycaw", None)
    monkeypatch.setitem(sys.modules, "pycaw.pycaw", None)

    with pytest.raises(RuntimeError, match="pycaw"):
        WindowsAdapter().set_volume(10)


def _install_wmi(monkeypatch: pytest.MonkeyPatch, methods: list[Any], readings: list[Any]) -> MagicMock:
    connection = MagicMock()
    connection.WmiMonitorBrightnessMethods.return_value = methods
    connection.WmiMonitorBrightness.return_value = readings
    module = types.ModuleType("wmi")
    module.WMI = lambda namespace: connection
    monkeypatch.setitem(sys.modules, "wmi", module)
    return connection


@pytest.mark.parametrize(("requested", "applied"), [(50, 50), (1, 5), (200, 100)])
def test_set_brightness_clamps_to_floor_and_ceiling(
    monkeypatch: pytest.MonkeyPatch, requested: int, applied: int
) -> None:
    method = MagicMock()
    _install_wmi(monkeypatch, [method], [])

    WindowsAdapter().set_brightness(requested)

    method.WmiSetBrightness.assert_called_once_with(Brightness=applied, Timeout=0)


def test_set_brightness_without_wmi_methods_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_wmi(monkeypatch, [], [])

    with pytest.raises(RuntimeError, match="WMI brightness"):
        WindowsAdapter().set_brightness(50)


def test_get_brightness_reads_first_monitor(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_wmi(monkeypatch, [], [MagicMock(CurrentBrightness=73)])

    assert WindowsAdapter().get_brightness() == 73


def test_get_brightness_without_readings_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_wmi(monkeypatch, [], [])

    with pytest.raises(RuntimeError, match="does not report"):
        WindowsAdapter().get_brightness()


def test_brightness_without_wmi_package_raises_install_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "wmi", None)

    with pytest.raises(RuntimeError, match="wmi package"):
        WindowsAdapter().get_brightness()


def test_media_is_a_noop_on_windows() -> None:
    adapter = WindowsAdapter()

    assert adapter.pause_media() == []
    assert adapter.resume_media(["x"]) is None


@pytest.mark.parametrize(("ok", "raises"), [(1, False), (0, True)])
def test_lock_screen_uses_lock_workstation(windll: MagicMock, ok: int, raises: bool) -> None:
    windll.user32.LockWorkStation.return_value = ok

    if raises:
        with pytest.raises(RuntimeError, match="LockWorkStation"):
            WindowsAdapter().lock_screen()
    else:
        WindowsAdapter().lock_screen()
    windll.user32.LockWorkStation.assert_called_once_with()


@pytest.mark.parametrize(("ok", "raises"), [(1, False), (0, True)])
def test_suspend_uses_set_suspend_state(windll: MagicMock, ok: int, raises: bool) -> None:
    windll.powrprof.SetSuspendState.return_value = ok

    if raises:
        with pytest.raises(RuntimeError, match="SetSuspendState"):
            WindowsAdapter().suspend()
    else:
        WindowsAdapter().suspend()
    windll.powrprof.SetSuspendState.assert_called_once_with(False, False, False)


@pytest.mark.parametrize("profile", ["power-saver", "balanced", "performance"])
def test_get_power_profile_matches_scheme_guid(monkeypatch: pytest.MonkeyPatch, profile: str) -> None:
    guid = WindowsAdapter._POWER_SCHEME_GUIDS[profile].upper()
    output = f"Power Scheme GUID: {guid}  (Some name)"
    fake = _RunRecorder(lambda args: subprocess.CompletedProcess(args, 0, stdout=output, stderr=""))
    monkeypatch.setattr(windows_module.subprocess, "run", fake)

    assert WindowsAdapter().get_power_profile() == profile
    assert fake.calls == [["powercfg", "/getactivescheme"]]


def test_get_power_profile_unknown_scheme_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _RunRecorder(lambda args: subprocess.CompletedProcess(args, 0, stdout="GUID: deadbeef (Custom)", stderr=""))
    monkeypatch.setattr(windows_module.subprocess, "run", fake)

    with pytest.raises(RuntimeError, match="not one of the known three"):
        WindowsAdapter().get_power_profile()


def test_set_power_profile_calls_powercfg_setactive(recorder: _RunRecorder) -> None:
    WindowsAdapter().set_power_profile("performance")

    assert recorder.calls == [["powercfg", "/setactive", WindowsAdapter._POWER_SCHEME_GUIDS["performance"]]]


def test_set_power_profile_rejects_unknown(recorder: _RunRecorder) -> None:
    with pytest.raises(RuntimeError, match="Unknown power profile"):
        WindowsAdapter().set_power_profile("turbo")
    assert recorder.calls == []


def test_close_tab_sends_ctrl_w(monkeypatch: pytest.MonkeyPatch) -> None:
    received: list[tuple[str, ...]] = []
    monkeypatch.setattr(windows_module.screen, "hotkey", lambda *keys: received.append(keys))

    WindowsAdapter().close_tab()

    assert received == [("ctrl", "w")]


def test_create_move_delete_folder_inside_tmp(tmp_path: Path, audit_log: Path) -> None:
    adapter = WindowsAdapter()
    created = tmp_path / "a" / "b"

    assert adapter.create_folder(str(created))["created"] is True
    assert adapter.create_folder(str(created))["created"] is False
    moved = adapter.move_folder(str(created), str(tmp_path / "c" / "d"))
    assert Path(moved["destination"]).is_dir()
    assert adapter.delete_folder(str(tmp_path / "c"))["deleted"] is True
    assert not (tmp_path / "c").exists()
    assert _audit_entries(audit_log)[-1]["success"] is True


def test_delete_folder_missing_path_raises(tmp_path: Path, audit_log: Path) -> None:
    with pytest.raises(FileNotFoundError):
        WindowsAdapter().delete_folder(str(tmp_path / "nope"))


def _deny_rmtree(monkeypatch: pytest.MonkeyPatch) -> None:
    def _raise(_path: Any, *_args: Any, **_kwargs: Any) -> None:
        raise PermissionError("denied")

    monkeypatch.setattr(windows_module.shutil, "rmtree", _raise)


def test_delete_folder_permission_error_without_force_admin(
    tmp_path: Path, audit_log: Path, monkeypatch: pytest.MonkeyPatch, windll: MagicMock
) -> None:
    target = tmp_path / "locked"
    target.mkdir()
    _deny_rmtree(monkeypatch)

    with pytest.raises(PermissionError):
        WindowsAdapter().delete_folder(str(target))

    windll.shell32.ShellExecuteW.assert_not_called()
    assert _audit_entries(audit_log)[-1]["success"] is False


def test_delete_folder_force_admin_runs_runas_rmdir_and_waits(
    tmp_path: Path, audit_log: Path, monkeypatch: pytest.MonkeyPatch, windll: MagicMock, clock: _FakeClock
) -> None:
    target = tmp_path / "locked"
    target.mkdir()
    real_rmtree = shutil.rmtree
    _deny_rmtree(monkeypatch)

    def _shell_execute(*args: Any) -> int:
        real_rmtree(target)
        return 42

    windll.shell32.ShellExecuteW.side_effect = _shell_execute

    result = WindowsAdapter().delete_folder(str(target), force_admin=True)

    windll.shell32.ShellExecuteW.assert_called_once_with(
        None, "runas", "cmd.exe", f'/c rmdir /s /q "{target}"', None, 0
    )
    assert result["elevation_mechanism"] == "uac_runas"
    assert clock.sleeps == []


def test_delete_file_force_admin_uses_del(
    tmp_path: Path, audit_log: Path, monkeypatch: pytest.MonkeyPatch, windll: MagicMock, clock: _FakeClock
) -> None:
    target = tmp_path / "locked.txt"
    target.write_text("x", encoding="utf-8")

    def _deny_unlink(self: Path, missing_ok: bool = False) -> None:
        raise PermissionError("denied")

    real_unlink = Path.unlink
    monkeypatch.setattr(windows_module.Path, "unlink", _deny_unlink)

    def _shell_execute(*args: Any) -> int:
        real_unlink(target)
        return 42

    windll.shell32.ShellExecuteW.side_effect = _shell_execute

    WindowsAdapter().delete_folder(str(target), force_admin=True)

    assert windll.shell32.ShellExecuteW.call_args.args[3] == f'/c del /f /q "{target}"'


@pytest.mark.parametrize("code", [0, 5, 32, 1223])
def test_delete_folder_force_admin_uac_declined_raises(
    tmp_path: Path, audit_log: Path, monkeypatch: pytest.MonkeyPatch, windll: MagicMock, clock: _FakeClock, code: int
) -> None:
    target = tmp_path / "locked"
    target.mkdir()
    _deny_rmtree(monkeypatch)
    windll.shell32.ShellExecuteW.return_value = code

    with pytest.raises(RuntimeError, match=str(code)):
        WindowsAdapter().delete_folder(str(target), force_admin=True)

    assert target.exists()
    assert clock.sleeps == []
    assert _audit_entries(audit_log)[-1]["success"] is False


def test_delete_folder_force_admin_times_out_with_fake_clock(
    tmp_path: Path, audit_log: Path, monkeypatch: pytest.MonkeyPatch, windll: MagicMock, clock: _FakeClock
) -> None:
    target = tmp_path / "locked"
    target.mkdir()
    _deny_rmtree(monkeypatch)
    windll.shell32.ShellExecuteW.return_value = 42

    with pytest.raises(RuntimeError, match="30 секунд"):
        WindowsAdapter().delete_folder(str(target), force_admin=True)

    assert sum(clock.sleeps) >= 30
    assert target.exists()


def test_switch_keyboard_layout_loads_klid_and_posts_message(windll: MagicMock) -> None:
    windll.user32.LoadKeyboardLayoutW.return_value = 0x4190419
    windll.user32.GetForegroundWindow.return_value = 777

    result = WindowsAdapter().switch_keyboard_layout("ru")

    windll.user32.LoadKeyboardLayoutW.assert_called_once_with("00000419", 1)
    windll.user32.PostMessageW.assert_called_once_with(777, 0x0050, 0, 0x4190419)
    assert result == {"layout": "ru", "klid": "00000419"}


def test_switch_keyboard_layout_without_foreground_window_skips_post(windll: MagicMock) -> None:
    windll.user32.LoadKeyboardLayoutW.return_value = 1
    windll.user32.GetForegroundWindow.return_value = 0

    WindowsAdapter().switch_keyboard_layout("en")

    windll.user32.PostMessageW.assert_not_called()


def test_switch_keyboard_layout_unknown_code_raises(windll: MagicMock) -> None:
    with pytest.raises(ValueError, match="Неизвестный код языка"):
        WindowsAdapter().switch_keyboard_layout("de")
    windll.user32.LoadKeyboardLayoutW.assert_not_called()


def test_switch_keyboard_layout_load_failure_raises(windll: MagicMock) -> None:
    windll.user32.LoadKeyboardLayoutW.return_value = 0

    with pytest.raises(RuntimeError, match="LoadKeyboardLayoutW failed"):
        WindowsAdapter().switch_keyboard_layout("uk")


def test_change_system_locale_launches_elevated_powershell(windll: MagicMock, audit_log: Path) -> None:
    windll.shell32.ShellExecuteW.return_value = 42

    result = WindowsAdapter().change_system_locale("uk")

    args = windll.shell32.ShellExecuteW.call_args.args
    assert args[1:3] == ("runas", "powershell.exe")
    assert "New-WinUserLanguageList 'uk-UA'" in args[3]
    assert result["locale"] == "uk-UA"
    assert _audit_entries(audit_log)[-1]["success"] is True


def test_change_system_locale_uac_declined_raises(windll: MagicMock, audit_log: Path) -> None:
    windll.shell32.ShellExecuteW.return_value = 1223

    with pytest.raises(RuntimeError, match="1223"):
        WindowsAdapter().change_system_locale("ru")
    assert _audit_entries(audit_log)[-1]["success"] is False


def test_battery_status_delegates_to_psutil(monkeypatch: pytest.MonkeyPatch) -> None:
    import psutil

    monkeypatch.setattr(psutil, "sensors_battery", lambda: MagicMock(percent=20.9, secsleft=600, power_plugged=True))

    assert WindowsAdapter().get_battery_status() == {
        "percent": 20,
        "time_remaining_minutes": 10,
        "is_charging": True,
    }


def test_check_system_updates_parses_last_line(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _RunRecorder(lambda args: subprocess.CompletedProcess(args, 0, stdout="warning\n3\n", stderr=""))
    monkeypatch.setattr(windows_module.subprocess, "run", fake)

    result = WindowsAdapter().check_system_updates()

    assert fake.calls[0][:4] == ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command"]
    assert fake.kwargs[0]["timeout"] == 180
    assert result == {"updates_available": True, "count": 3, "details": "Доступно обновлений: 3."}


def test_check_system_updates_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _RunRecorder(lambda args: subprocess.CompletedProcess(args, 0, stdout="0\n", stderr=""))
    monkeypatch.setattr(windows_module.subprocess, "run", fake)

    result = WindowsAdapter().check_system_updates()

    assert result["updates_available"] is False
    assert result["details"] == "Обновлений нет."


def test_check_system_updates_nonzero_exit_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _RunRecorder(lambda args: subprocess.CompletedProcess(args, 1, stdout="", stderr="COM error"))
    monkeypatch.setattr(windows_module.subprocess, "run", fake)

    with pytest.raises(RuntimeError, match="COM error"):
        WindowsAdapter().check_system_updates()


def test_check_system_updates_timeout_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    def _timeout(args: list[str], **_kwargs: Any) -> Any:
        raise subprocess.TimeoutExpired(cmd=args, timeout=180)

    monkeypatch.setattr(windows_module.subprocess, "run", _timeout)

    with pytest.raises(RuntimeError, match="180 секунд"):
        WindowsAdapter().check_system_updates()
