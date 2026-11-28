from __future__ import annotations

import asyncio
import subprocess
from typing import Any

import pytest

from core.dispatcher import CommandDispatcher
from core.models import CommandStatus
from modules.cmd_executor import executor as executor_module
from modules.cmd_executor import handlers as handlers_module
from modules.cmd_executor import service_layer
from modules.cmd_executor.domain import WhitelistedCommand
from modules.cmd_executor.executor import SubprocessCommandExecutor
from modules.cmd_executor.ports import CommandExecutorPort
from modules.cmd_executor.whitelist import WHITELIST

_INJECTIONS: tuple[str, ...] = (
    "uptime; rm -rf ~",
    "uptime && reboot",
    "uptime || shutdown now",
    "uptime | sh",
    "$(rm -rf ~)",
    "`reboot`",
    "uptime > /etc/passwd",
    "uptime\nreboot",
    "uptime ",
    " uptime",
    "UPTIME",
    "../uptime",
    "rm",
    "ls -la /",
    "__class__",
)


class _RecordingRun:
    def __init__(self) -> None:
        self.calls: list[tuple[list[str], dict[str, Any]]] = []

    def __call__(self, argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append((list(argv), kwargs))
        return subprocess.CompletedProcess(argv, 0, stdout="ok", stderr="")


@pytest.fixture
def fake_run(monkeypatch: pytest.MonkeyPatch) -> _RecordingRun:
    recorder = _RecordingRun()
    monkeypatch.setattr(executor_module.subprocess, "run", recorder)
    return recorder


@pytest.mark.parametrize("name", sorted(WHITELIST))
def test_every_whitelisted_name_runs_its_fixed_argv(
    fake_run: _RecordingRun, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.setattr("modules.cmd_executor.domain.platform.system", lambda: "Linux")

    result = service_layer.run_command(SubprocessCommandExecutor(), name)

    expected = WHITELIST[name]
    expected_argv = expected["Linux"] if isinstance(expected, dict) else expected
    assert fake_run.calls == [(expected_argv, fake_run.calls[0][1])]
    assert fake_run.calls[0][1]["shell"] is False
    assert result["returncode"] == 0


@pytest.mark.parametrize("name", _INJECTIONS)
def test_injection_like_names_are_rejected_without_running_anything(fake_run: _RecordingRun, name: str) -> None:
    with pytest.raises(ValueError, match="белый список"):
        service_layer.run_command(SubprocessCommandExecutor(), name)
    assert fake_run.calls == []


@pytest.mark.parametrize("name", [None, ""])
def test_missing_name_is_rejected(fake_run: _RecordingRun, name: str | None) -> None:
    with pytest.raises(ValueError, match="Не указано имя команды"):
        service_layer.run_command(SubprocessCommandExecutor(), name)
    assert fake_run.calls == []


def test_run_command_delegates_to_injected_port() -> None:
    class _FakePort:
        def __init__(self) -> None:
            self.names: list[str] = []

        def run_whitelisted(self, name: str, timeout_seconds: float = 10.0) -> dict[str, Any]:
            self.names.append(name)
            return {"name": name, "returncode": 0, "stdout": "", "stderr": ""}

    port = _FakePort()
    assert isinstance(port, CommandExecutorPort)

    result = service_layer.run_command(port, "uptime")

    assert port.names == ["uptime"]
    assert result["name"] == "uptime"


def test_platform_specific_entry_resolves_per_os(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("modules.cmd_executor.domain.platform.system", lambda: "Windows")

    assert WhitelistedCommand.resolve("disk_usage").argv[0] == "wmic"


def test_platform_specific_entry_rejected_on_unlisted_os(
    fake_run: _RecordingRun, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("modules.cmd_executor.domain.platform.system", lambda: "FreeBSD")

    with pytest.raises(ValueError, match="FreeBSD"):
        service_layer.run_command(SubprocessCommandExecutor(), "disk_usage")
    assert fake_run.calls == []


def test_whitelist_entries_contain_no_shell_metacharacters() -> None:
    forbidden = (";", "&", "|", "$", "`", ">", "<", "\n")
    for entry in WHITELIST.values():
        argv_lists = entry.values() if isinstance(entry, dict) else [entry]
        for argv in argv_lists:
            assert argv
            for token in argv:
                assert not any(char in token for char in forbidden), token


def test_run_command_is_registered_as_dangerous() -> None:
    dispatcher = CommandDispatcher()
    handlers_module.register_commands(dispatcher)

    commands = {c.name: c for c in dispatcher.list_commands()}

    assert commands["run_command"].dangerous is True


def test_dispatch_run_command_requires_confirmation_before_running(fake_run: _RecordingRun) -> None:
    dispatcher = CommandDispatcher()
    handlers_module.register_commands(dispatcher)

    pending = asyncio.run(dispatcher.dispatch("run_command", {"name": "uptime"}))

    assert pending.status == CommandStatus.CONFIRMATION_REQUIRED
    assert fake_run.calls == []

    executed = asyncio.run(dispatcher.confirm(pending.token, approved=True))

    assert executed.status == CommandStatus.EXECUTED
    assert [argv for argv, _ in fake_run.calls] == [["uptime"]]


def test_dispatch_run_command_rejected_name_is_failed_response(fake_run: _RecordingRun) -> None:
    dispatcher = CommandDispatcher()
    handlers_module.register_commands(dispatcher)

    response = asyncio.run(dispatcher.dispatch_preconfirmed("run_command", {"name": "uptime; reboot"}))

    assert response.status == CommandStatus.FAILED
    assert "белый список" in response.message
    assert fake_run.calls == []


def test_extra_params_never_reach_argv(fake_run: _RecordingRun) -> None:
    dispatcher = CommandDispatcher()
    handlers_module.register_commands(dispatcher)

    asyncio.run(
        dispatcher.dispatch_preconfirmed("run_command", {"name": "uptime", "args": ["; reboot"], "argv": ["rm"]})
    )

    assert [argv for argv, _ in fake_run.calls] == [["uptime"]]


@pytest.mark.xfail(
    reason=(
        "BUG: WhitelistedCommand.resolve возвращает тот же list-объект из WHITELIST, "
        "мутация .argv у результата меняет сам белый список (modules/cmd_executor/domain.py:21-24)"
    ),
    strict=True,
)
def test_resolved_argv_is_isolated_from_whitelist_table() -> None:
    resolved = WhitelistedCommand.resolve("uptime")
    resolved.argv.append("--injected")
    try:
        assert WHITELIST["uptime"] == ["uptime"]
    finally:
        if WHITELIST["uptime"] != ["uptime"]:
            WHITELIST["uptime"].remove("--injected")
