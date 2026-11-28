from __future__ import annotations

import asyncio
import io
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from modules.plugin_agent import sandbox_runner
from modules.plugin_agent.sandbox_runner import PluginSandboxError, run_in_sandbox

_OK_PLUGIN = (
    "class _P:\n"
    "    name = 'p'\n"
    "    description = 'd'\n"
    "    trigger_patterns = []\n"
    "\n"
    "    def execute(self, params):\n"
    "        return {'echo': params}\n"
    "\n"
    "plugin = _P()\n"
)


def _plugin_with_execute(body: str, prelude: str = "") -> str:
    return (
        prelude
        + "class _P:\n"
        "    name = 'p'\n"
        "    description = 'd'\n"
        "    trigger_patterns = []\n"
        "\n"
        "    def execute(self, params):\n"
        f"        {body}\n"
        "\n"
        "plugin = _P()\n"
    )


def _run_main(
    monkeypatch: pytest.MonkeyPatch, plugin_path: Path, stdin_text: str
) -> tuple[int, str]:
    stdout = io.StringIO()
    monkeypatch.setattr(sys, "argv", ["sandbox_runner", str(plugin_path)])
    monkeypatch.setattr(sys, "stdin", io.StringIO(stdin_text))
    monkeypatch.setattr(sys, "stdout", stdout)
    exit_code = 0
    try:
        sandbox_runner._main()
    except SystemExit as exc:
        exit_code = int(exc.code or 0)
    return exit_code, stdout.getvalue()


def _write(tmp_path: Path, source: str) -> Path:
    path = tmp_path / "sandboxed_plugin.py"
    path.write_text(source, encoding="utf-8")
    return path


def test_main_writes_ok_payload_with_parsed_params(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _write(tmp_path, _OK_PLUGIN)

    exit_code, output = _run_main(monkeypatch, path, json.dumps({"x": 1, "text": "привет"}))

    assert exit_code == 0
    assert json.loads(output) == {"ok": True, "result": {"echo": {"x": 1, "text": "привет"}}}


@pytest.mark.parametrize("stdin_text", ["", "   \n"])
def test_main_treats_empty_stdin_as_empty_params(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stdin_text: str
) -> None:
    path = _write(tmp_path, _OK_PLUGIN)

    exit_code, output = _run_main(monkeypatch, path, stdin_text)

    assert exit_code == 0
    assert json.loads(output)["result"] == {"echo": {}}


@pytest.mark.parametrize("stdin_text", ["{not json", "{'a': 1}", "[1, 2"])
def test_main_reports_malformed_stdin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stdin_text: str) -> None:
    path = _write(tmp_path, _OK_PLUGIN)

    exit_code, output = _run_main(monkeypatch, path, stdin_text)

    payload = json.loads(output)
    assert exit_code == 1
    assert payload["ok"] is False
    assert payload["error"]


def test_main_reports_plugin_exception_message(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _write(tmp_path, _plugin_with_execute("raise ValueError('плагин упал')"))

    exit_code, output = _run_main(monkeypatch, path, "{}")

    assert exit_code == 1
    assert json.loads(output) == {"ok": False, "error": "плагин упал"}


def test_main_reports_exception_raised_at_import(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _write(tmp_path, "raise RuntimeError('import time failure')\n")

    exit_code, output = _run_main(monkeypatch, path, "{}")

    assert exit_code == 1
    assert json.loads(output) == {"ok": False, "error": "import time failure"}


def test_main_reports_missing_plugin_instance(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _write(tmp_path, "value = 42\n")

    exit_code, output = _run_main(monkeypatch, path, "{}")

    assert exit_code == 1
    assert "plugin" in json.loads(output)["error"]


def test_main_reports_missing_plugin_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    exit_code, output = _run_main(monkeypatch, tmp_path / "absent.py", "{}")

    assert exit_code == 1
    assert json.loads(output)["ok"] is False


def test_main_rejects_forbidden_import_before_executing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    marker = tmp_path / "ran.marker"
    source = f"open({str(marker)!r}, 'w').close()\nimport keyring\n" + _OK_PLUGIN
    path = _write(tmp_path, source)

    exit_code, output = _run_main(monkeypatch, path, "{}")

    assert exit_code == 1
    assert "forbidden import 'keyring'" in json.loads(output)["error"]
    assert not marker.exists()


def test_main_reports_unserializable_result_as_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _write(tmp_path, _plugin_with_execute("return {'value': object()}"))

    exit_code, output = _run_main(monkeypatch, path, "{}")

    payload = json.loads(output)
    assert exit_code == 1
    assert payload["ok"] is False


@pytest.mark.xfail(
    reason=(
        "BUG: _main shares sys.stdout with the plugin; any print() inside execute() is prepended "
        "to the JSON payload and run_in_sandbox then reports the plugin as crashed"
    ),
    strict=True,
)
def test_main_output_stays_valid_json_when_plugin_prints(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _write(tmp_path, _plugin_with_execute("print('debug'); return {'a': 1}"))

    exit_code, output = _run_main(monkeypatch, path, "{}")

    assert exit_code == 0
    assert json.loads(output) == {"ok": True, "result": {"a": 1}}


class _FakeProcess:
    def __init__(self, stdout: bytes = b"", stderr: bytes = b"", returncode: int = 0, hang: bool = False) -> None:
        self._stdout = stdout
        self._stderr = stderr
        self.returncode = returncode
        self._hang = hang
        self.killed = False
        self.waited = False
        self.received: bytes | None = None

    async def communicate(self, data: bytes) -> tuple[bytes, bytes]:
        self.received = data
        if self._hang:
            await asyncio.sleep(3600)
        return self._stdout, self._stderr

    def kill(self) -> None:
        self.killed = True

    async def wait(self) -> int:
        self.waited = True
        return -9


def _patch_subprocess(monkeypatch: pytest.MonkeyPatch, process: _FakeProcess) -> dict[str, Any]:
    captured: dict[str, Any] = {}

    async def _fake_exec(*args: Any, **kwargs: Any) -> _FakeProcess:
        captured["args"] = args
        captured["kwargs"] = kwargs
        return process

    monkeypatch.setattr(sandbox_runner.asyncio, "create_subprocess_exec", _fake_exec)
    return captured


async def test_run_in_sandbox_times_out_and_kills_process(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    process = _FakeProcess(hang=True)
    _patch_subprocess(monkeypatch, process)
    monkeypatch.setattr(sandbox_runner, "_TIMEOUT_SECONDS", 0.05)

    with pytest.raises(PluginSandboxError, match="timed out"):
        await run_in_sandbox(tmp_path / "slow.py", {})

    assert process.killed is True
    assert process.waited is True


async def test_run_in_sandbox_passes_params_and_minimal_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ASSISTANT_API_TOKEN", "must-not-leak")
    monkeypatch.setenv("GROQ_API_KEY", "must-not-leak-either")
    process = _FakeProcess(stdout=json.dumps({"ok": True, "result": {"r": 1}}).encode())
    captured = _patch_subprocess(monkeypatch, process)

    result = await run_in_sandbox(tmp_path / "p.py", {"q": "ж"})

    env = captured["kwargs"]["env"]
    assert result == {"r": 1}
    assert json.loads(process.received or b"") == {"q": "ж"}
    assert "ASSISTANT_API_TOKEN" not in env
    assert "GROQ_API_KEY" not in env
    assert set(env) <= set(sandbox_runner._ENV_ALLOWLIST) | {"PYTHONPATH"}
    assert captured["kwargs"]["cwd"] != str(Path.cwd())


@pytest.mark.parametrize(
    ("stdout", "returncode", "match"),
    [
        (json.dumps({"ok": False, "error": "причина"}).encode(), 1, "причина"),
        (json.dumps({"ok": False}).encode(), 1, "failed"),
        (b"not json at all", 0, "crashed"),
        (b"", 1, "crashed"),
        (json.dumps({"ok": True, "result": {}}).encode(), 3, "crashed"),
    ],
)
async def test_run_in_sandbox_maps_failures_to_sandbox_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, stdout: bytes, returncode: int, match: str
) -> None:
    _patch_subprocess(monkeypatch, _FakeProcess(stdout=stdout, returncode=returncode, stderr=b"trace"))

    with pytest.raises(PluginSandboxError, match=match):
        await run_in_sandbox(tmp_path / "p.py", {})


@pytest.mark.parametrize("result", [None, [1, 2], "text", 5])
async def test_run_in_sandbox_non_dict_result_becomes_empty_dict(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, result: Any
) -> None:
    _patch_subprocess(monkeypatch, _FakeProcess(stdout=json.dumps({"ok": True, "result": result}).encode()))

    assert await run_in_sandbox(tmp_path / "p.py", {}) == {}
