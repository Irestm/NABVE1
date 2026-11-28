from __future__ import annotations

from pathlib import Path

import pytest

from modules.plugin_agent.plugin_metadata import PluginMetadataError, read_plugin_metadata
from modules.plugin_agent.sandbox_runner import _sandboxed_env

_VALID: str = (
    "from typing import Any\n"
    "from modules.plugin_agent.plugin_interface import PluginBase\n"
    "class TimePlugin(PluginBase):\n"
    "    name = 'plugin_time'\n"
    "    description: str = 'Says the time.'\n"
    "    trigger_patterns = ['который час', 'what time is it']\n"
    "    def execute(self, params: dict[str, Any]) -> dict[str, Any]:\n"
    "        return {}\n"
    "plugin = TimePlugin()\n"
)


def test_valid_plugin_metadata_is_read_without_running_code() -> None:
    metadata = read_plugin_metadata("raise SystemExit('must not run')\n" + _VALID)

    assert metadata.class_name == "TimePlugin"
    assert metadata.name == "plugin_time"
    assert metadata.description == "Says the time."
    assert metadata.trigger_patterns == ["который час", "what time is it"]


def test_bundled_plugin_metadata_is_readable() -> None:
    source: str = (Path(__file__).resolve().parents[3] / "modules" / "plugins" / "current_time.py").read_text(
        encoding="utf-8"
    )

    metadata = read_plugin_metadata(source)

    assert metadata.name == "plugin_current_time"
    assert "what time is it" in metadata.trigger_patterns


@pytest.mark.parametrize(
    "source",
    [
        "def broken(:\n",
        "x = 1\n",
        "plugin = object\n",
        "plugin = make_plugin()\n",
        "class P:\n    name = 'p'\n    def execute(self, params):\n        return {}\nplugin = P(1)\n",
        "plugin = Missing()\n",
        "class P:\n    name = 'p'\nplugin = P()\n",
        "class P:\n    name = ''\n    def execute(self, params):\n        return {}\nplugin = P()\n",
        "class P:\n    name = 'p' + 'x'.upper()\n    def execute(self, params):\n        return {}\nplugin = P()\n",
        "class P:\n    name = 'p'\n    description = 5\n    def execute(self, params):\n        return {}\nplugin = P()\n",
        "class P:\n    name = 'p'\n    trigger_patterns = ['a', 1]\n    def execute(self, params):\n"
        "        return {}\nplugin = P()\n",
        "class P:\n    name = 'p'\n    trigger_patterns = build()\n    def execute(self, params):\n"
        "        return {}\nplugin = P()\n",
    ],
)
def test_invalid_plugin_metadata_is_rejected(source: str) -> None:
    with pytest.raises(PluginMetadataError):
        read_plugin_metadata(source)


def test_sandbox_env_hides_real_home_and_data_dirs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", "/home/real-user")
    monkeypatch.setenv("ASSISTANT_DATA_DIR", "/real/data")
    monkeypatch.setenv("ASSISTANT_API_TOKEN", "secret")

    env = _sandboxed_env(tmp_path)

    assert env["HOME"] == str(tmp_path)
    assert env["ASSISTANT_DATA_DIR"] == str(tmp_path / "data")
    assert env["ASSISTANT_LOGS_DIR"] == str(tmp_path / "logs")
    assert "ASSISTANT_API_TOKEN" not in env
