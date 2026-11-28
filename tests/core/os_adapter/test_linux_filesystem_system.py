from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import psutil
import pytest

from core.os_adapter import base as base_module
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
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")


def _which_only(*available: str) -> Callable[[str], str | None]:
    return lambda name: f"/usr/bin/{name}" if name in available else None


@pytest.fixture
def audit_log(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "audit.log"
    monkeypatch.setattr(base_module, "_AUDIT_LOG_PATH", path)
    return path


@pytest.fixture
def recorder(monkeypatch: pytest.MonkeyPatch) -> _RunRecorder:
    fake = _RunRecorder()
    monkeypatch.setattr(linux_module.subprocess, "run", fake)
    return fake


def _audit_entries(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _deny_rmtree(monkeypatch: pytest.MonkeyPatch) -> None:
    def _raise(_path: Any, *_args: Any, **_kwargs: Any) -> None:
        raise PermissionError("denied")

    monkeypatch.setattr(linux_module.shutil, "rmtree", _raise)


def test_create_folder_creates_nested_dirs(tmp_path: Path) -> None:
    target = tmp_path / "a" / "b"

    result = LinuxAdapter().create_folder(str(target))

    assert target.is_dir()
    assert result == {"path": str(target), "created": True}


def test_create_folder_reports_existing_folder(tmp_path: Path) -> None:
    result = LinuxAdapter().create_folder(str(tmp_path))

    assert result["created"] is False
    assert "уже существует" in result["message"]


def test_move_folder_moves_into_new_parent(tmp_path: Path) -> None:
    source = tmp_path / "src"
    source.mkdir()
    (source / "file.txt").write_text("x", encoding="utf-8")
    destination = tmp_path / "nested" / "dst"

    result = LinuxAdapter().move_folder(str(source), str(destination))

    assert not source.exists()
    assert (destination / "file.txt").read_text(encoding="utf-8") == "x"
    assert result["destination"] == str(destination)


def test_move_folder_missing_source_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="Источник не найден"):
        LinuxAdapter().move_folder(str(tmp_path / "missing"), str(tmp_path / "dst"))
    assert not (tmp_path / "dst").exists()


def test_delete_folder_removes_dir_and_audits(tmp_path: Path, audit_log: Path) -> None:
    target = tmp_path / "victim"
    (target / "inner").mkdir(parents=True)

    result = LinuxAdapter().delete_folder(str(target))

    assert not target.exists()
    assert result == {"path": str(target), "deleted": True, "used_elevation": False}
    entries = _audit_entries(audit_log)
    assert entries[-1]["action"] == "delete_folder"
    assert entries[-1]["success"] is True


def test_delete_folder_removes_single_file(tmp_path: Path, audit_log: Path) -> None:
    target = tmp_path / "file.txt"
    target.write_text("x", encoding="utf-8")

    LinuxAdapter().delete_folder(str(target))

    assert not target.exists()


def test_delete_folder_missing_path_raises(tmp_path: Path, audit_log: Path) -> None:
    with pytest.raises(FileNotFoundError, match="Путь не найден"):
        LinuxAdapter().delete_folder(str(tmp_path / "nope"))


def test_delete_folder_permission_error_without_force_admin_is_reraised_and_audited(
    tmp_path: Path, audit_log: Path, monkeypatch: pytest.MonkeyPatch, recorder: _RunRecorder
) -> None:
    target = tmp_path / "protected"
    target.mkdir()
    _deny_rmtree(monkeypatch)

    with pytest.raises(PermissionError):
        LinuxAdapter().delete_folder(str(target), force_admin=False)

    assert target.exists()
    assert recorder.calls == []
    entry = _audit_entries(audit_log)[-1]
    assert entry["success"] is False
    assert "force_admin" in entry["detail"]


def test_delete_folder_force_admin_uses_pkexec_with_double_dash(
    tmp_path: Path, audit_log: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "protected"
    target.mkdir()
    real_rmtree = shutil.rmtree
    _deny_rmtree(monkeypatch)
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("pkexec", "sudo"))

    def _respond(args: list[str]) -> Any:
        real_rmtree(target)
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

    fake = _RunRecorder(_respond)
    monkeypatch.setattr(linux_module.subprocess, "run", fake)

    result = LinuxAdapter().delete_folder(str(target), force_admin=True)

    assert fake.calls == [["pkexec", "rm", "-rf", "--", str(target)]]
    assert fake.kwargs[0]["stdin"] is subprocess.DEVNULL
    assert fake.kwargs[0]["timeout"] == linux_module._ELEVATED_COMMAND_TIMEOUT_SECONDS
    assert result["used_elevation"] is True
    assert result["elevation_mechanism"] == "pkexec"
    assert _audit_entries(audit_log)[-1]["elevation_mechanism"] == "pkexec"


def test_delete_folder_force_admin_falls_back_to_sudo(
    tmp_path: Path, audit_log: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "protected"
    target.mkdir()
    real_rmtree = shutil.rmtree
    _deny_rmtree(monkeypatch)
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("sudo"))

    def _respond(args: list[str]) -> Any:
        real_rmtree(target)
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

    fake = _RunRecorder(_respond)
    monkeypatch.setattr(linux_module.subprocess, "run", fake)

    result = LinuxAdapter().delete_folder(str(target), force_admin=True)

    assert fake.calls == [["sudo", "rm", "-rf", "--", str(target)]]
    assert result["elevation_mechanism"] == "sudo"


def test_delete_folder_force_admin_without_elevation_tool_raises(
    tmp_path: Path, audit_log: Path, monkeypatch: pytest.MonkeyPatch, recorder: _RunRecorder
) -> None:
    target = tmp_path / "protected"
    target.mkdir()
    _deny_rmtree(monkeypatch)
    monkeypatch.setattr(linux_module.shutil, "which", _which_only())

    with pytest.raises(RuntimeError, match="pkexec or sudo"):
        LinuxAdapter().delete_folder(str(target), force_admin=True)

    assert recorder.calls == []
    assert _audit_entries(audit_log)[-1]["success"] is False


def test_delete_folder_elevated_failure_when_path_survives(
    tmp_path: Path, audit_log: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "protected"
    target.mkdir()
    _deny_rmtree(monkeypatch)
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("pkexec"))
    fake = _RunRecorder(lambda args: subprocess.CompletedProcess(args, 126, stdout="", stderr="Not authorized"))
    monkeypatch.setattr(linux_module.subprocess, "run", fake)

    with pytest.raises(RuntimeError, match="Not authorized"):
        LinuxAdapter().delete_folder(str(target), force_admin=True)

    assert target.exists()
    entry = _audit_entries(audit_log)[-1]
    assert entry["success"] is False
    assert entry["detail"] == "Not authorized"


def test_delete_folder_elevated_reports_failure_if_zero_exit_but_path_remains(
    tmp_path: Path, audit_log: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "protected"
    target.mkdir()
    _deny_rmtree(monkeypatch)
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("pkexec"))
    monkeypatch.setattr(linux_module.subprocess, "run", _RunRecorder())

    with pytest.raises(RuntimeError, match="Elevated deletion failed"):
        LinuxAdapter().delete_folder(str(target), force_admin=True)


def test_run_elevated_converts_timeout_into_completed_process(monkeypatch: pytest.MonkeyPatch) -> None:
    def _timeout(args: list[str], **_kwargs: Any) -> Any:
        raise subprocess.TimeoutExpired(cmd=args, timeout=1)

    monkeypatch.setattr(linux_module.subprocess, "run", _timeout)

    result = linux_module._run_elevated(["pkexec", "true"])

    assert result.returncode == 124
    assert "Timed out" in result.stderr


def test_switch_keyboard_layout_reorders_existing_xkb_layouts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("setxkbmap"))

    def _respond(args: list[str]) -> Any:
        if args == ["setxkbmap", "-query"]:
            return subprocess.CompletedProcess(args, 0, stdout="rules: evdev\nlayout: us,ru,ua\n", stderr="")
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

    fake = _RunRecorder(_respond)
    monkeypatch.setattr(linux_module.subprocess, "run", fake)

    result = LinuxAdapter().switch_keyboard_layout("uk")

    assert fake.calls[-1] == ["setxkbmap", "ua,us,ru"]
    assert result == {"layout": "ua", "backend": "setxkbmap"}


def test_switch_keyboard_layout_single_layout_when_query_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("setxkbmap"))

    def _respond(args: list[str]) -> Any:
        code = 1 if args[-1] == "-query" else 0
        return subprocess.CompletedProcess(args, code, stdout="", stderr="")

    fake = _RunRecorder(_respond)
    monkeypatch.setattr(linux_module.subprocess, "run", fake)

    LinuxAdapter().switch_keyboard_layout("ru")

    assert fake.calls[-1] == ["setxkbmap", "ru"]


def test_switch_keyboard_layout_falls_back_to_gsettings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("setxkbmap", "gsettings"))

    def _respond(args: list[str]) -> Any:
        code = 0 if args[0] == "gsettings" else 1
        return subprocess.CompletedProcess(args, code, stdout="", stderr="")

    fake = _RunRecorder(_respond)
    monkeypatch.setattr(linux_module.subprocess, "run", fake)

    result = LinuxAdapter().switch_keyboard_layout("en")

    assert fake.calls[-1] == ["gsettings", "set", "org.gnome.desktop.input-sources", "sources", "[('xkb','us')]"]
    assert result["backend"] == "gsettings"
    assert "gsettings" in result["message"]


def test_switch_keyboard_layout_gsettings_failure_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("gsettings"))
    fake = _RunRecorder(lambda args: subprocess.CompletedProcess(args, 1, stdout="", stderr="no schema"))
    monkeypatch.setattr(linux_module.subprocess, "run", fake)

    with pytest.raises(RuntimeError, match="no schema"):
        LinuxAdapter().switch_keyboard_layout("ru")


def test_switch_keyboard_layout_without_tools_raises(monkeypatch: pytest.MonkeyPatch, recorder: _RunRecorder) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only())

    with pytest.raises(RuntimeError, match="setxkbmap"):
        LinuxAdapter().switch_keyboard_layout("ru")
    assert recorder.calls == []


def test_change_system_locale_requires_localectl(monkeypatch: pytest.MonkeyPatch, recorder: _RunRecorder) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("pkexec"))

    with pytest.raises(RuntimeError, match="localectl"):
        LinuxAdapter().change_system_locale("ru")
    assert recorder.calls == []


def test_change_system_locale_elevates_via_pkexec(
    monkeypatch: pytest.MonkeyPatch, recorder: _RunRecorder, audit_log: Path
) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("localectl", "pkexec"))

    result = LinuxAdapter().change_system_locale("uk")

    assert recorder.calls == [["pkexec", "localectl", "set-locale", "LANG=uk_UA.UTF-8"]]
    assert recorder.kwargs[0]["stdin"] is subprocess.DEVNULL
    assert result["locale"] == "uk_UA.UTF-8"
    assert _audit_entries(audit_log)[-1]["action"] == "change_system_locale"


def test_change_system_locale_without_elevation_runs_plain(
    monkeypatch: pytest.MonkeyPatch, recorder: _RunRecorder, audit_log: Path
) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("localectl"))

    result = LinuxAdapter().change_system_locale("en")

    assert recorder.calls == [["localectl", "set-locale", "LANG=en_US.UTF-8"]]
    assert result["elevation_mechanism"] is None


def test_change_system_locale_failure_raises_and_audits(monkeypatch: pytest.MonkeyPatch, audit_log: Path) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("localectl", "sudo"))
    fake = _RunRecorder(
        lambda args: subprocess.CompletedProcess(args, 1, stdout="", stderr="sudo: a password is required")
    )
    monkeypatch.setattr(linux_module.subprocess, "run", fake)

    with pytest.raises(RuntimeError, match="password is required"):
        LinuxAdapter().change_system_locale("ru")

    assert fake.calls[0][0] == "sudo"
    assert _audit_entries(audit_log)[-1]["success"] is False


def test_battery_status_without_battery(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(linux_module.psutil, "sensors_battery", lambda: None)

    result = LinuxAdapter().get_battery_status()

    assert result["percent"] is None
    assert "нет батареи" in result["message"]


def test_battery_status_with_battery(monkeypatch: pytest.MonkeyPatch) -> None:
    battery = MagicMock(percent=87.6, secsleft=3600, power_plugged=False)
    monkeypatch.setattr(linux_module.psutil, "sensors_battery", lambda: battery)

    assert LinuxAdapter().get_battery_status() == {
        "percent": 87,
        "time_remaining_minutes": 60,
        "is_charging": False,
    }


def test_battery_status_unknown_time_left(monkeypatch: pytest.MonkeyPatch) -> None:
    battery = MagicMock(percent=50, secsleft=psutil.POWER_TIME_UNLIMITED, power_plugged=True)
    monkeypatch.setattr(linux_module.psutil, "sensors_battery", lambda: battery)

    assert LinuxAdapter().get_battery_status()["time_remaining_minutes"] is None


def test_check_updates_apt_counts_upgradable_lines(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("apt", "dnf"))
    output = "Listing... Done\npkg-a/jammy 1.1 amd64 [upgradable from: 1.0]\npkg-b/jammy 2 amd64\n"
    fake = _RunRecorder(lambda args: subprocess.CompletedProcess(args, 0, stdout=output, stderr=""))
    monkeypatch.setattr(linux_module.subprocess, "run", fake)

    result = LinuxAdapter().check_system_updates()

    assert fake.calls == [["apt", "list", "--upgradable"]]
    assert result["count"] == 2
    assert result["updates_available"] is True


@pytest.mark.parametrize(("returncode", "available", "count"), [(100, True, 2), (0, False, 0)])
def test_check_updates_dnf_uses_exit_code(
    monkeypatch: pytest.MonkeyPatch, returncode: int, available: bool, count: int
) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("dnf"))
    output = "Last metadata expiration check: 0:01:00 ago\n\nkernel.x86_64 6.1 updates\nbash.x86_64 5.2 updates\n"
    fake = _RunRecorder(lambda args: subprocess.CompletedProcess(args, returncode, stdout=output, stderr=""))
    monkeypatch.setattr(linux_module.subprocess, "run", fake)

    result = LinuxAdapter().check_system_updates()

    assert result["updates_available"] is available
    assert result["count"] == count


def test_check_updates_dnf_error_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("dnf"))
    fake = _RunRecorder(lambda args: subprocess.CompletedProcess(args, 1, stdout="", stderr="repo down"))
    monkeypatch.setattr(linux_module.subprocess, "run", fake)

    with pytest.raises(RuntimeError, match="repo down"):
        LinuxAdapter().check_system_updates()


def test_check_updates_pacman_counts_lines(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only("pacman"))
    fake = _RunRecorder(lambda args: subprocess.CompletedProcess(args, 0, stdout="a 1 -> 2\n", stderr=""))
    monkeypatch.setattr(linux_module.subprocess, "run", fake)

    result = LinuxAdapter().check_system_updates()

    assert fake.calls == [["pacman", "-Qu"]]
    assert result["count"] == 1


def test_check_updates_without_package_manager(monkeypatch: pytest.MonkeyPatch, recorder: _RunRecorder) -> None:
    monkeypatch.setattr(linux_module.shutil, "which", _which_only())

    result = LinuxAdapter().check_system_updates()

    assert result["updates_available"] is False
    assert result["count"] is None
    assert recorder.calls == []
