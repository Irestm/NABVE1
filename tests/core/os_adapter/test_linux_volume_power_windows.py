from __future__ import annotations

import subprocess
from collections.abc import Callable
from typing import Any
from unittest.mock import MagicMock

import pytest

from core.os_adapter import linux as linux_module
from core.os_adapter.linux import LinuxAdapter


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
        return MagicMock(returncode=0, stdout="", stderr="")


def _which_only(*available: str) -> Callable[[str], str | None]:
    return lambda name: f"/usr/bin/{name}" if name in available else None


@pytest.fixture
def no_popen(monkeypatch: pytest.MonkeyPatch) -> None:
    def _forbidden(*_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("Popen must not be called in this test")

    monkeypatch.setattr(linux_module.subprocess, "Popen", _forbidden)


def _install_run(monkeypatch: pytest.MonkeyPatch, recorder: _RunRecorder) -> _RunRecorder:
    monkeypatch.setattr(linux_module.subprocess, "run", recorder)
    return recorder


def test_set_volume_with_pactl_builds_sink_command(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("pactl", "amixer"))
    recorder = _install_run(monkeypatch, _RunRecorder())

    LinuxAdapter().set_volume(42)

    assert recorder.calls == [["pactl", "set-sink-volume", "@DEFAULT_SINK@", "42%"]]
    assert recorder.kwargs[0].get("check") is True


@pytest.mark.parametrize(("requested", "applied"), [(150, "100%"), (-20, "0%")])
def test_set_volume_clamps_to_valid_range(
    monkeypatch: pytest.MonkeyPatch, no_popen: None, requested: int, applied: str
) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("pactl"))
    recorder = _install_run(monkeypatch, _RunRecorder())

    LinuxAdapter().set_volume(requested)

    assert recorder.calls[0][-1] == applied


def test_set_volume_falls_back_to_amixer(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("amixer"))
    recorder = _install_run(monkeypatch, _RunRecorder())

    LinuxAdapter().set_volume(30)

    assert recorder.calls == [["amixer", "-D", "pulse", "sset", "Master", "30%"]]


def test_volume_without_any_tool_raises_install_hint(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only())
    recorder = _install_run(monkeypatch, _RunRecorder())

    with pytest.raises(RuntimeError, match="pactl"):
        LinuxAdapter().set_volume(10)
    with pytest.raises(RuntimeError, match="pactl"):
        LinuxAdapter().get_volume()
    assert recorder.calls == []


def test_get_volume_parses_pactl_output(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("pactl"))
    output = "Volume: front-left: 45875 /  70% / -9.29 dB,   front-right: 45875 /  70% / -9.29 dB"
    recorder = _install_run(monkeypatch, _RunRecorder(lambda _a: MagicMock(returncode=0, stdout=output)))

    assert LinuxAdapter().get_volume() == 70
    assert recorder.calls == [["pactl", "get-sink-volume", "@DEFAULT_SINK@"]]


def test_get_volume_parses_amixer_output(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("amixer"))
    output = "Simple mixer control 'Master',0\n  Front Left: Playback 26214 [40%] [on]\n"
    recorder = _install_run(monkeypatch, _RunRecorder(lambda _a: MagicMock(returncode=0, stdout=output)))

    assert LinuxAdapter().get_volume() == 40
    assert recorder.calls == [["amixer", "get", "Master"]]


def test_get_volume_raises_on_unparseable_output(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("pactl"))
    _install_run(monkeypatch, _RunRecorder(lambda _a: MagicMock(returncode=0, stdout="garbage")))

    with pytest.raises(RuntimeError, match="Could not parse volume"):
        LinuxAdapter().get_volume()


def test_set_volume_propagates_nonzero_exit(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("pactl"))

    def _fail(args: list[str]) -> Any:
        raise subprocess.CalledProcessError(1, args)

    _install_run(monkeypatch, _RunRecorder(_fail))

    with pytest.raises(subprocess.CalledProcessError):
        LinuxAdapter().set_volume(50)


def test_change_volume_reads_then_sets_clamped(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("pactl"))

    def _respond(args: list[str]) -> Any:
        if args[1] == "get-sink-volume":
            return MagicMock(returncode=0, stdout="front-left: 1 / 95% / 0 dB")
        return MagicMock(returncode=0, stdout="")

    recorder = _install_run(monkeypatch, _RunRecorder(_respond))

    LinuxAdapter().change_volume(10)

    assert recorder.calls[-1] == ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "100%"]


@pytest.mark.parametrize(
    ("method", "tool", "expected"),
    [
        ("mute", "pactl", ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "1"]),
        ("unmute", "pactl", ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "0"]),
        ("mute", "amixer", ["amixer", "set", "Master", "mute"]),
        ("unmute", "amixer", ["amixer", "set", "Master", "unmute"]),
    ],
)
def test_mute_and_unmute_commands(
    monkeypatch: pytest.MonkeyPatch, no_popen: None, method: str, tool: str, expected: list[str]
) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only(tool))
    recorder = _install_run(monkeypatch, _RunRecorder())

    getattr(LinuxAdapter(), method)()

    assert recorder.calls == [expected]


@pytest.mark.parametrize(("mute_output", "expected"), [("Mute: yes", True), ("Mute: no", False)])
def test_toggle_mute_pactl_reports_new_state(
    monkeypatch: pytest.MonkeyPatch, no_popen: None, mute_output: str, expected: bool
) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("pactl"))

    def _respond(args: list[str]) -> Any:
        if args[1] == "get-sink-mute":
            return MagicMock(returncode=0, stdout=mute_output)
        return MagicMock(returncode=0, stdout="")

    recorder = _install_run(monkeypatch, _RunRecorder(_respond))

    assert LinuxAdapter().toggle_mute() is expected
    assert recorder.calls[0] == ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"]


@pytest.mark.parametrize(("amixer_output", "expected"), [("[40%] [off]", True), ("[40%] [on]", False)])
def test_toggle_mute_amixer_reports_new_state(
    monkeypatch: pytest.MonkeyPatch, no_popen: None, amixer_output: str, expected: bool
) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("amixer"))
    recorder = _install_run(monkeypatch, _RunRecorder(lambda _a: MagicMock(returncode=0, stdout=amixer_output)))

    assert LinuxAdapter().toggle_mute() is expected
    assert recorder.calls == [["amixer", "set", "Master", "toggle"]]


def test_shutdown_prefers_systemctl(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("systemctl", "shutdown"))
    recorder = _install_run(monkeypatch, _RunRecorder())

    LinuxAdapter().shutdown()

    assert recorder.calls == [["/usr/bin/systemctl", "poweroff"]]


def test_restart_falls_back_to_shutdown_on_path(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("shutdown"))
    recorder = _install_run(monkeypatch, _RunRecorder())

    LinuxAdapter().restart()

    assert recorder.calls == [["/usr/bin/shutdown", "-r", "now"]]


def test_shutdown_uses_absolute_sbin_path_when_not_on_path(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only())
    monkeypatch.setattr(linux_module.Path, "exists", lambda self: str(self) == "/sbin/shutdown")
    recorder = _install_run(monkeypatch, _RunRecorder())

    LinuxAdapter().shutdown()

    assert recorder.calls == [["/sbin/shutdown", "-h", "now"]]


def test_shutdown_without_any_tool_raises(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only())
    monkeypatch.setattr(linux_module.Path, "exists", lambda self: False)
    recorder = _install_run(monkeypatch, _RunRecorder())

    with pytest.raises(RuntimeError, match="systemctl"):
        LinuxAdapter().shutdown()
    assert recorder.calls == []


def test_list_windows_parses_wmctrl_listing(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("wmctrl"))
    listing = (
        "0x01 0 host Mozilla Firefox — Новая вкладка\n"
        "0x02 -1 host Desktop\n"
        "broken\n"
    )
    recorder = _install_run(monkeypatch, _RunRecorder(lambda _a: MagicMock(returncode=0, stdout=listing)))

    assert LinuxAdapter().list_windows() == ["Mozilla Firefox — Новая вкладка", "Desktop"]
    assert recorder.calls == [["wmctrl", "-l"]]


def test_window_commands_require_wmctrl(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only())
    recorder = _install_run(monkeypatch, _RunRecorder())

    with pytest.raises(RuntimeError, match="wmctrl"):
        LinuxAdapter().list_windows()
    with pytest.raises(RuntimeError, match="wmctrl"):
        LinuxAdapter().focus_window("x")
    with pytest.raises(RuntimeError, match="wmctrl"):
        LinuxAdapter().close_application("x")
    assert recorder.calls == []


@pytest.mark.parametrize(("returncode", "expected"), [(0, True), (1, False)])
def test_focus_window_maps_returncode(
    monkeypatch: pytest.MonkeyPatch, no_popen: None, returncode: int, expected: bool
) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("wmctrl"))
    recorder = _install_run(monkeypatch, _RunRecorder(lambda _a: MagicMock(returncode=returncode)))

    assert LinuxAdapter().focus_window("Telegram") is expected
    assert recorder.calls == [["wmctrl", "-a", "Telegram"]]


def test_hide_window_by_name_uses_wmctrl_hidden_flag(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("wmctrl", "xdotool"))
    recorder = _install_run(monkeypatch, _RunRecorder())

    assert LinuxAdapter().hide_window("Telegram") is True
    assert recorder.calls == [["wmctrl", "-r", "Telegram", "-b", "add,hidden"]]


def test_hide_active_window_uses_xdotool_minimize(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("xdotool"))
    recorder = _install_run(monkeypatch, _RunRecorder(lambda _a: MagicMock(returncode=1)))

    assert LinuxAdapter().hide_window(None) is False
    assert recorder.calls == [["xdotool", "getactivewindow", "windowminimize"]]


def test_hide_active_window_requires_xdotool(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("wmctrl"))
    _install_run(monkeypatch, _RunRecorder())

    with pytest.raises(RuntimeError, match="xdotool"):
        LinuxAdapter().hide_window(None)


def test_close_window_by_name_delegates_to_wmctrl_close(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("wmctrl"))
    recorder = _install_run(monkeypatch, _RunRecorder())

    assert LinuxAdapter().close_window("Telegram") is True
    assert recorder.calls == [["wmctrl", "-c", "Telegram"]]


def test_close_active_window_uses_xdotool(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("xdotool"))
    recorder = _install_run(monkeypatch, _RunRecorder())

    assert LinuxAdapter().close_window(None) is True
    assert recorder.calls == [["xdotool", "getactivewindow", "windowclose"]]


def test_open_application_url_goes_through_xdg_open(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only())
    launched: list[list[str]] = []
    process = MagicMock()
    process.wait.return_value = 0

    def _popen(argv: list[str], **_kwargs: Any) -> MagicMock:
        launched.append(list(argv))
        return process

    monkeypatch.setattr(linux_module.subprocess, "Popen", _popen)

    assert LinuxAdapter().open_application("https://example.com") is True
    assert launched == [["xdg-open", "https://example.com"]]
    process.wait.assert_called_once_with(timeout=linux_module._OPEN_APPLICATION_GRACE_SECONDS)


@pytest.mark.parametrize(
    ("method", "args", "screen_fn"),
    [
        ("click", (3, 4, "right"), "click"),
        ("move_mouse", (5, 6), "move_mouse"),
        ("type_text", ("hello",), "type_text"),
        ("press_key", ("enter",), "press_key"),
    ],
)
def test_input_methods_delegate_to_screen_module(
    monkeypatch: pytest.MonkeyPatch, method: str, args: tuple[Any, ...], screen_fn: str
) -> None:
    received: list[tuple[Any, ...]] = []
    monkeypatch.setattr(linux_module.screen, screen_fn, lambda *a: received.append(a))

    getattr(LinuxAdapter(), method)(*args)

    assert received == [args]


def test_close_tab_sends_ctrl_w_hotkey(monkeypatch: pytest.MonkeyPatch) -> None:
    received: list[tuple[str, ...]] = []
    monkeypatch.setattr(linux_module.screen, "hotkey", lambda *keys: received.append(keys))

    LinuxAdapter().close_tab()

    assert received == [("ctrl", "w")]


def test_resume_media_without_playerctl_is_noop(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only())
    recorder = _install_run(monkeypatch, _RunRecorder())

    LinuxAdapter().resume_media(["spotify"])

    assert recorder.calls == []


def test_set_power_profile_propagates_nonzero_exit(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("powerprofilesctl"))

    def _fail(args: list[str]) -> Any:
        raise subprocess.CalledProcessError(1, args)

    _install_run(monkeypatch, _RunRecorder(_fail))

    with pytest.raises(subprocess.CalledProcessError):
        LinuxAdapter().set_power_profile("balanced")


def test_get_power_profile_rejects_unexpected_output(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("powerprofilesctl"))
    _install_run(monkeypatch, _RunRecorder(lambda _a: MagicMock(returncode=0, stdout="turbo\n")))

    with pytest.raises(RuntimeError, match="Unexpected powerprofilesctl output"):
        LinuxAdapter().get_power_profile()


def test_pause_media_returns_empty_when_listing_fails(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("playerctl"))
    recorder = _install_run(monkeypatch, _RunRecorder(lambda _a: MagicMock(returncode=1, stdout="")))

    assert LinuxAdapter().pause_media() == []
    assert recorder.calls == [["playerctl", "--list-all"]]


def test_pause_media_skips_player_whose_pause_fails(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("playerctl"))

    def _respond(args: list[str]) -> Any:
        if args[1] == "--list-all":
            return MagicMock(returncode=0, stdout="spotify\nfirefox\n")
        if args[-1] == "status":
            return MagicMock(returncode=0, stdout="Playing\n")
        return MagicMock(returncode=0 if args[2] == "firefox" else 1, stdout="")

    _install_run(monkeypatch, _RunRecorder(_respond))

    assert LinuxAdapter().pause_media() == ["firefox"]


def test_suspend_propagates_systemctl_failure(monkeypatch: pytest.MonkeyPatch, no_popen: None) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("systemctl", "loginctl"))

    def _fail(args: list[str]) -> Any:
        raise subprocess.CalledProcessError(1, args)

    recorder = _install_run(monkeypatch, _RunRecorder(_fail))

    with pytest.raises(subprocess.CalledProcessError):
        LinuxAdapter().suspend()
    assert recorder.calls == [["systemctl", "suspend"]]


def test_lock_screen_skips_missing_binaries_without_running_them(
    monkeypatch: pytest.MonkeyPatch, no_popen: None
) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("xdg-screensaver"))
    recorder = _install_run(monkeypatch, _RunRecorder())

    LinuxAdapter().lock_screen()

    assert recorder.calls == [["xdg-screensaver", "lock"]]
