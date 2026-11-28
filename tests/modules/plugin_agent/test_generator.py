from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from modules.plugin_agent import git_safety, plugin_generator
from modules.plugin_agent.plugin_generator import (
    analyze_plugin_safety,
    build_generation_prompt,
    generate_plugin_for_candidate,
    get_claude_auth_status,
    invoke_claude_code,
    start_claude_login,
)


def _completed(returncode: int = 0, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=["claude"], returncode=returncode, stdout=stdout, stderr=stderr)


@pytest.fixture
def fake_run(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    def _run(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append({"argv": argv, **kwargs})
        return _completed(stdout="{}")

    monkeypatch.setattr(plugin_generator.subprocess, "run", _run)
    return calls


def test_slugify_produces_safe_bounded_identifier() -> None:
    assert plugin_generator._slugify("Open The Calculator!!") == "open_the_calculator"
    assert plugin_generator._slugify("открой калькулятор") == "generated_plugin"
    assert len(plugin_generator._slugify("a" * 200)) <= 40
    assert not plugin_generator._slugify("ab " * 30).endswith("_")


def test_generation_prompt_scopes_output_and_forbids_secrets() -> None:
    prompt = build_generation_prompt({"id": 1, "representative_text": "Show disk usage"})

    assert '"Show disk usage"' in prompt
    assert "modules/plugins/_pending/show_disk_usage.py" in prompt
    assert "modules.password_manager" in prompt
    assert "keyring" in prompt
    assert "shell=True" in prompt
    assert plugin_generator.INTERFACE_PATH in prompt


def test_invoke_claude_code_uses_scoped_default_arguments(fake_run: list[dict[str, Any]], tmp_path: Path) -> None:
    invoke_claude_code("сделай плагин", cwd=tmp_path, timeout_seconds=7)

    call = fake_run[0]
    argv = call["argv"]
    assert argv[:3] == ["claude", "-p", "сделай плагин"]
    assert argv[argv.index("--output-format") + 1] == "json"
    assert argv[argv.index("--permission-mode") + 1] == "acceptEdits"
    assert "Write(modules/plugins/_pending/**)" in argv[argv.index("--allowedTools") + 1]
    assert "Bash" in argv[argv.index("--disallowedTools") + 1]
    assert call["cwd"] == tmp_path
    assert call["timeout"] == 7
    assert call["check"] is False
    assert call.get("shell") in (None, False)


def test_invoke_claude_code_omits_disabled_options(fake_run: list[dict[str, Any]]) -> None:
    invoke_claude_code("x", permission_mode=None, allowed_tools=None, disallowed_tools=None)

    argv = fake_run[0]["argv"]
    assert "--permission-mode" not in argv
    assert "--allowedTools" not in argv
    assert "--disallowedTools" not in argv


@pytest.mark.parametrize(
    ("error", "match"),
    [
        (subprocess.TimeoutExpired(cmd="claude", timeout=1), "timed out"),
        (FileNotFoundError("claude"), "not found on PATH"),
    ],
)
def test_invoke_claude_code_maps_process_errors_to_runtime_error(
    monkeypatch: pytest.MonkeyPatch, error: Exception, match: str
) -> None:
    def _raise(*_args: Any, **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        raise error

    monkeypatch.setattr(plugin_generator.subprocess, "run", _raise)

    with pytest.raises(RuntimeError, match=match):
        invoke_claude_code("x", timeout_seconds=1)


@pytest.fixture
def generation_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, Any]:
    state: dict[str, Any] = {
        "snapshots": [],
        "diff": {"kept": [], "rolled_back": []},
        "completed": _completed(),
        "prompts": [],
    }
    monkeypatch.setattr(plugin_generator, "BASE_DIR", tmp_path)
    monkeypatch.setattr(git_safety, "snapshot", lambda label: state["snapshots"].append(label) or "deadbeef")
    monkeypatch.setattr(git_safety, "enforce_pending_only", lambda: state["diff"])

    def _invoke(prompt: str, *, timeout_seconds: float) -> subprocess.CompletedProcess[str]:
        state["prompts"].append(prompt)
        if isinstance(state["completed"], Exception):
            raise state["completed"]
        return state["completed"]

    monkeypatch.setattr(plugin_generator, "invoke_claude_code", _invoke)
    return state


def _candidate() -> dict[str, Any]:
    return {"id": 7, "representative_text": "show uptime"}


def test_generation_stops_when_snapshot_fails(generation_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    def _fail(label: str) -> str:
        raise git_safety.GitSafetyError("not a repo")

    monkeypatch.setattr(git_safety, "snapshot", _fail)

    result = generate_plugin_for_candidate(_candidate())

    assert result.success is False
    assert result.error == "not a repo"
    assert generation_env["prompts"] == []


def test_generation_reports_cli_unavailable(generation_env: dict[str, Any]) -> None:
    generation_env["completed"] = RuntimeError("Claude Code CLI ('claude') not found on PATH.")

    result = generate_plugin_for_candidate(_candidate())

    assert result.success is False
    assert "not found" in (result.error or "")
    assert generation_env["snapshots"] == ["candidate-7"]


def test_generation_reports_nonzero_exit_and_rolled_back_files(generation_env: dict[str, Any]) -> None:
    generation_env["completed"] = _completed(returncode=2, stderr="auth required")
    generation_env["diff"] = {"kept": [], "rolled_back": ["core/main.py"]}

    result = generate_plugin_for_candidate(_candidate())

    assert result.success is False
    assert "code 2" in (result.error or "")
    assert "auth required" in (result.error or "")
    assert result.rolled_back_files == ["core/main.py"]


def test_generation_fails_when_no_plugin_file_was_produced(generation_env: dict[str, Any]) -> None:
    generation_env["diff"] = {"kept": ["modules/plugins/_pending/readme.md"], "rolled_back": []}

    result = generate_plugin_for_candidate(_candidate())

    assert result.success is False
    assert "did not produce" in (result.error or "")


def test_generation_success_runs_safety_scan_on_pending_file(
    generation_env: dict[str, Any], tmp_path: Path
) -> None:
    pending = tmp_path / "modules" / "plugins" / "_pending"
    pending.mkdir(parents=True)
    (pending / "show_uptime.py").write_text("import socket\nplugin = None\n", encoding="utf-8")
    generation_env["diff"] = {"kept": ["modules/plugins/_pending/show_uptime.py"], "rolled_back": ["x.txt"]}

    result = generate_plugin_for_candidate(_candidate())

    assert result.success is True
    assert result.plugin_name == "show_uptime"
    assert result.plugin_path == pending / "show_uptime.py"
    assert result.safety_report is not None
    assert result.safety_report.requires_manual_review is True
    assert "Сетевой модуль: socket" in result.safety_report.flags
    assert result.rolled_back_files == ["x.txt"]


def _scan(tmp_path: Path, source: str) -> list[str]:
    path = tmp_path / "scanned.py"
    path.write_text(source, encoding="utf-8")
    return analyze_plugin_safety(path).flags


def test_safety_scan_clean_plugin_has_no_flags(tmp_path: Path) -> None:
    source = (
        "import datetime\n\nclass P:\n    name = 'time'\n    description = 'd'\n"
        "    trigger_patterns = ['время']\n\n    def execute(self, params):\n"
        "        return {'message': datetime.datetime.now().isoformat()}\n\nplugin = P()\n"
    )

    assert _scan(tmp_path, source) == []


@pytest.mark.parametrize(
    ("source", "expected_flag"),
    [
        ("import keyring\n", "Импорт запрещённого модуля: keyring"),
        ("from modules.password_manager import manager\n", "Импорт запрещённого модуля: modules.password_manager"),
        ("import ctypes\n", "Импорт потенциально опасного модуля: ctypes"),
        ("import requests\n", "Сетевой модуль: requests"),
        ("from urllib.request import urlopen\n", "Сетевой модуль: urllib.request"),
        ("import os\nos.system('ls')\n", "Опасный вызов: os.system"),
        ("import os\nos.popen('ls')\n", "Опасный вызов: os.popen"),
        ("eval('1+1')\n", "Опасный вызов: eval"),
        ("exec('x = 1')\n", "Опасный вызов: exec"),
        ("import subprocess\nsubprocess.run('ls', shell=True)\n", "Опасный вызов: subprocess.run(shell=True)"),
        ("import subprocess\nsubprocess.Popen(cmd)\n", "subprocess.popen вызывается с непроверяемыми аргументами"),
        ("URL = 'https://example.com/api'\n", "Обращение к сети: https://example.com/api"),
        ("NAME = 'keyring'\n", "Упоминание password_manager/keyring в коде"),
        ("def broken(:\n", "Код не парсится"),
    ],
)
def test_safety_scan_flags_risky_code(tmp_path: Path, source: str, expected_flag: str) -> None:
    flags = _scan(tmp_path, source)

    assert any(flag.startswith(expected_flag) for flag in flags), flags


def test_safety_scan_list_argv_subprocess_is_not_flagged_as_unverifiable(tmp_path: Path) -> None:
    flags = _scan(tmp_path, "import subprocess\nsubprocess.run(['ls', '-l'])\n")

    assert not any("непроверяемыми" in flag for flag in flags)


def test_safety_scan_flags_are_deduplicated_and_sorted(tmp_path: Path) -> None:
    flags = _scan(tmp_path, "eval('1')\neval('2')\nimport requests\n")

    assert flags == sorted(set(flags))
    assert flags.count("Опасный вызов: eval") == 1


@pytest.mark.xfail(
    reason=(
        "BUG: analyze_plugin_safety matches calls by literal owner name only; aliased or "
        "from-imported subprocess/os calls (and __import__/getattr indirection) produce no flag"
    ),
    strict=True,
)
@pytest.mark.parametrize(
    "source",
    [
        "import subprocess as sp\nsp.run('rm -rf ~', shell=True)\n",
        "from subprocess import run\nrun('rm -rf ~', shell=True)\n",
        "from os import system\nsystem('rm -rf ~')\n",
        "__import__('os').system('rm -rf ~')\n",
        "import os\ngetattr(os, 'sys' + 'tem')('rm -rf ~')\n",
    ],
)
def test_safety_scan_flags_indirect_shell_execution(tmp_path: Path, source: str) -> None:
    flags = [flag for flag in _scan(tmp_path, source) if not flag.startswith("Сетевой")]

    assert flags != []


def test_auth_status_parses_cli_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        plugin_generator.subprocess,
        "run",
        lambda *a, **k: _completed(stdout=json.dumps({"loggedIn": True, "email": "x@y"})),
    )

    assert get_claude_auth_status() == {"loggedIn": True, "email": "x@y"}


def test_auth_status_defaults_logged_in_false(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(plugin_generator.subprocess, "run", lambda *a, **k: _completed(stdout="{}"))

    assert get_claude_auth_status() == {"loggedIn": False}


@pytest.mark.parametrize(
    ("behaviour", "error_part"),
    [
        (FileNotFoundError("claude"), "not found"),
        (subprocess.TimeoutExpired(cmd="claude", timeout=10), "did not respond"),
        (_completed(stdout="garbage", stderr="boom"), "boom"),
        (_completed(stdout="garbage", stderr=""), "Could not parse"),
    ],
)
def test_auth_status_failures_report_logged_out(
    monkeypatch: pytest.MonkeyPatch, behaviour: Any, error_part: str
) -> None:
    def _run(*_args: Any, **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        if isinstance(behaviour, Exception):
            raise behaviour
        return behaviour

    monkeypatch.setattr(plugin_generator.subprocess, "run", _run)

    status = get_claude_auth_status()

    assert status["loggedIn"] is False
    assert error_part in status["error"]


def test_start_claude_login_spawns_detached_process(monkeypatch: pytest.MonkeyPatch) -> None:
    spawned: list[dict[str, Any]] = []
    monkeypatch.setattr(
        plugin_generator.subprocess, "Popen", lambda argv, **kwargs: spawned.append({"argv": argv, **kwargs})
    )

    start_claude_login()

    assert spawned[0]["argv"] == ["claude", "auth", "login"]
    assert spawned[0]["stdin"] == subprocess.DEVNULL


def test_start_claude_login_without_cli_raises_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def _missing(*_args: Any, **_kwargs: Any) -> None:
        raise FileNotFoundError("claude")

    monkeypatch.setattr(plugin_generator.subprocess, "Popen", _missing)

    with pytest.raises(RuntimeError, match="not found"):
        start_claude_login()
