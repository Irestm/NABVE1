from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterator

import pytest

from core.dispatcher import CommandDispatcher
from modules.plugin_agent import plugin_loader
from modules.plugin_agent.plugin_loader import PluginRegistry

_LOADED_PREFIX = "modules.plugins._loaded."


def _plugin_source(name: str, triggers: list[str], description: str = "Тестовый плагин") -> str:
    return (
        "class _P:\n"
        f"    name = {name!r}\n"
        f"    description = {description!r}\n"
        f"    trigger_patterns = {triggers!r}\n"
        "\n"
        "    def execute(self, params):\n"
        "        return {}\n"
        "\n"
        "plugin = _P()\n"
    )


@pytest.fixture
def plugins_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    directory = tmp_path / "plugins"
    directory.mkdir()
    monkeypatch.setattr(plugin_loader, "PLUGINS_DIR", directory)
    before = {name for name in sys.modules if name.startswith(_LOADED_PREFIX)}
    yield directory
    for name in [n for n in sys.modules if n.startswith(_LOADED_PREFIX) and n not in before]:
        sys.modules.pop(name, None)


@pytest.fixture
def registry() -> PluginRegistry:
    return PluginRegistry(CommandDispatcher())


@pytest.fixture
def loader_logs(caplog: pytest.LogCaptureFixture) -> Iterator[pytest.LogCaptureFixture]:
    logger = logging.getLogger(plugin_loader.__name__)
    logger.addHandler(caplog.handler)
    caplog.set_level(logging.DEBUG, logger=plugin_loader.__name__)
    yield caplog
    logger.removeHandler(caplog.handler)


def _write(directory: Path, filename: str, source: str) -> Path:
    path = directory / filename
    path.write_text(source, encoding="utf-8")
    return path


def test_load_file_returns_loaded_plugin_for_valid_file(plugins_dir: Path, registry: PluginRegistry) -> None:
    path = _write(plugins_dir, "hr_valid.py", _plugin_source("hr_valid", ["скажи тест"]))

    loaded = registry.load_file(path)

    assert loaded is not None
    assert loaded.name == "hr_valid"
    assert loaded.trigger_patterns == ["скажи тест"]
    assert loaded.file_path == path
    assert loaded.module_name == _LOADED_PREFIX + "hr_valid"


@pytest.mark.parametrize(
    "filename",
    ["_private.py", "notes.txt"],
)
def test_load_file_ignores_private_and_non_python_files(
    plugins_dir: Path, registry: PluginRegistry, filename: str
) -> None:
    path = _write(plugins_dir, filename, _plugin_source("ignored", []))

    assert registry.load_file(path) is None


def test_load_file_ignores_files_outside_plugins_dir(
    plugins_dir: Path, registry: PluginRegistry, tmp_path: Path
) -> None:
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    path = _write(outside, "hr_outside.py", _plugin_source("hr_outside", []))

    assert registry.load_file(path) is None


def test_load_file_returns_none_for_missing_file(plugins_dir: Path, registry: PluginRegistry) -> None:
    assert registry.load_file(plugins_dir / "hr_missing.py") is None


@pytest.mark.parametrize(
    "source",
    [
        "def broken(:\n",
        "raise RuntimeError('boom at import')\n",
        "import module_that_does_not_exist_xyz\n",
        "x = 1\n",
        "plugin = object()\n",
        "class _P:\n    name = ''\n    description = 'd'\n    trigger_patterns = []\n"
        "    def execute(self, params):\n        return {}\nplugin = _P()\n",
    ],
)
def test_broken_plugin_does_not_crash_loader_and_is_cleaned_up(
    plugins_dir: Path, registry: PluginRegistry, source: str, loader_logs: pytest.LogCaptureFixture
) -> None:
    path = _write(plugins_dir, "hr_broken.py", source)

    assert registry.load_file(path) is None
    assert _LOADED_PREFIX + "hr_broken" not in sys.modules
    assert loader_logs.records


def test_forbidden_plugin_is_refused_and_not_executed(
    plugins_dir: Path, registry: PluginRegistry, tmp_path: Path, loader_logs: pytest.LogCaptureFixture
) -> None:
    marker = tmp_path / "executed.marker"
    source = (
        f"open({str(marker)!r}, 'w').close()\n"
        "import keyring\n" + _plugin_source("hr_forbidden", ["секрет"])
    )
    path = _write(plugins_dir, "hr_forbidden.py", source)

    assert registry.load_file(path) is None
    assert not marker.exists()
    assert "forbidden import 'keyring'" in loader_logs.text


def test_load_all_skips_broken_and_forbidden_and_registers_the_rest(
    plugins_dir: Path, registry: PluginRegistry
) -> None:
    _write(plugins_dir, "hr_good.py", _plugin_source("hr_good", ["хорошая команда"]))
    _write(plugins_dir, "hr_bad.py", "def broken(:\n")
    _write(plugins_dir, "hr_evil.py", "from keyring import get_password\n" + _plugin_source("hr_evil", ["зло"]))

    registry.load_all()

    assert set(registry.plugins) == {"hr_good"}
    assert registry.match_command("хорошая команда") == "hr_good"
    assert registry.match_command("зло") is None


def test_reload_file_replaces_triggers_of_updated_plugin(plugins_dir: Path, registry: PluginRegistry) -> None:
    dispatcher = registry._dispatcher
    path = _write(plugins_dir, "hr_update.py", _plugin_source("hr_update", ["старая фраза"], "v1"))
    registry.reload_file(path)
    assert registry.match_command("старая фраза") == "hr_update"

    _write(plugins_dir, "hr_update.py", _plugin_source("hr_update", ["новая фраза"], "v2"))
    registry.reload_file(path)

    assert registry.match_command("новая фраза") == "hr_update"
    assert registry.match_command("старая фраза") is None
    assert registry.plugins["hr_update"].description == "v2"
    assert [c.name for c in dispatcher.list_commands()] == ["hr_update"]


def test_reload_with_broken_update_keeps_previous_version(plugins_dir: Path, registry: PluginRegistry) -> None:
    path = _write(plugins_dir, "hr_keep.py", _plugin_source("hr_keep", ["держи фразу"]))
    registry.reload_file(path)

    _write(plugins_dir, "hr_keep.py", "def broken(:\n")
    registry.reload_file(path)

    assert registry.match_command("держи фразу") == "hr_keep"


def test_reload_with_forbidden_update_keeps_previous_version_registered(
    plugins_dir: Path, registry: PluginRegistry
) -> None:
    path = _write(plugins_dir, "hr_turn.py", _plugin_source("hr_turn", ["безопасная фраза"]))
    registry.reload_file(path)

    _write(plugins_dir, "hr_turn.py", "import keyring\n" + _plugin_source("hr_turn", ["злая фраза"]))
    registry.reload_file(path)

    assert registry.match_command("злая фраза") is None
    assert registry.match_command("безопасная фраза") == "hr_turn"


def test_unregister_by_path_removes_plugin(plugins_dir: Path, registry: PluginRegistry) -> None:
    path = _write(plugins_dir, "hr_gone.py", _plugin_source("hr_gone", ["удаляемая"]))
    registry.reload_file(path)

    registry.unregister_by_path(path)

    assert "hr_gone" not in registry.plugins
    assert registry.match_command("удаляемая") is None
    assert not registry._dispatcher.is_registered("hr_gone")
    assert _LOADED_PREFIX + "hr_gone" not in sys.modules


class _FakeObserver:
    instances: list["_FakeObserver"] = []

    def __init__(self) -> None:
        self.handler: Any = None
        self.watched: str | None = None
        self.recursive: bool | None = None
        self.daemon = False
        self.started = False
        _FakeObserver.instances.append(self)

    def schedule(self, handler: Any, path: str, recursive: bool = False) -> None:
        self.handler = handler
        self.watched = path
        self.recursive = recursive

    def start(self) -> None:
        self.started = True


@pytest.fixture
def hot_reload(
    plugins_dir: Path, registry: PluginRegistry, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Any]:
    import watchdog.observers

    _FakeObserver.instances = []
    monkeypatch.setattr(watchdog.observers, "Observer", _FakeObserver)
    monkeypatch.setattr(plugin_loader, "_registry", registry)
    observer = plugin_loader.start_hot_reload()
    assert isinstance(observer, _FakeObserver)
    yield observer.handler


def _event(path: Path, *, is_directory: bool = False) -> SimpleNamespace:
    return SimpleNamespace(is_directory=is_directory, src_path=str(path))


def test_start_hot_reload_watches_plugins_dir(plugins_dir: Path, hot_reload: Any) -> None:
    observer = _FakeObserver.instances[-1]

    assert observer.watched == str(plugins_dir)
    assert observer.recursive is False
    assert observer.started is True
    assert observer.daemon is True


def test_hot_reload_created_and_modified_events_register_and_update(
    plugins_dir: Path, registry: PluginRegistry, hot_reload: Any
) -> None:
    path = _write(plugins_dir, "hr_live.py", _plugin_source("hr_live", ["первая версия"]))
    hot_reload.on_created(_event(path))
    assert registry.match_command("первая версия") == "hr_live"

    _write(plugins_dir, "hr_live.py", _plugin_source("hr_live", ["вторая, обновлённая версия"]))
    hot_reload.on_modified(_event(path))

    assert registry.match_command("вторая, обновлённая версия") == "hr_live"
    assert registry.match_command("первая версия") is None


def test_hot_reload_broken_file_does_not_raise(
    plugins_dir: Path, registry: PluginRegistry, hot_reload: Any
) -> None:
    path = _write(plugins_dir, "hr_live_broken.py", "raise SystemError('half written')\n")

    hot_reload.on_modified(_event(path))

    assert "hr_live_broken" not in registry.plugins


def test_hot_reload_forbidden_file_is_not_registered(
    plugins_dir: Path, registry: PluginRegistry, hot_reload: Any
) -> None:
    path = _write(
        plugins_dir, "hr_live_evil.py", "import modules.password_manager\n" + _plugin_source("hr_live_evil", ["зло"])
    )

    hot_reload.on_created(_event(path))

    assert "hr_live_evil" not in registry.plugins


def test_hot_reload_ignores_directories_private_and_foreign_files(
    plugins_dir: Path, registry: PluginRegistry, hot_reload: Any, tmp_path: Path
) -> None:
    private = _write(plugins_dir, "_hidden.py", _plugin_source("hr_hidden", []))
    foreign_dir = tmp_path / "foreign"
    foreign_dir.mkdir()
    foreign = _write(foreign_dir, "hr_foreign.py", _plugin_source("hr_foreign", []))

    hot_reload.on_created(_event(private))
    hot_reload.on_created(_event(foreign))
    hot_reload.on_created(_event(plugins_dir, is_directory=True))

    assert registry.plugins == {}


def test_hot_reload_deleted_event_unregisters(
    plugins_dir: Path, registry: PluginRegistry, hot_reload: Any
) -> None:
    path = _write(plugins_dir, "hr_del.py", _plugin_source("hr_del", ["удали меня"]))
    hot_reload.on_created(_event(path))
    path.unlink()

    hot_reload.on_deleted(_event(path))

    assert "hr_del" not in registry.plugins


def test_start_hot_reload_without_watchdog_returns_none(
    monkeypatch: pytest.MonkeyPatch, registry: PluginRegistry
) -> None:
    monkeypatch.setitem(sys.modules, "watchdog.observers", None)
    monkeypatch.setattr(plugin_loader, "_registry", registry)

    assert plugin_loader.start_hot_reload() is None


def test_get_registry_before_init_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(plugin_loader, "_registry", None)

    with pytest.raises(RuntimeError):
        plugin_loader.get_registry()
    assert plugin_loader.match_command("что угодно") is None


@pytest.mark.xfail(
    reason=(
        "BUG: PluginRegistry.load_file runs spec.loader.exec_module in the main backend process, "
        "so a plugin's module-level code executes unsandboxed (full env, no timeout) at load time"
    ),
    strict=True,
)
def test_plugin_top_level_code_does_not_run_in_main_process(
    plugins_dir: Path, registry: PluginRegistry, tmp_path: Path
) -> None:
    marker = tmp_path / "top_level_ran.marker"
    source = f"open({str(marker)!r}, 'w').close()\n" + _plugin_source("hr_side_effect", [])
    path = _write(plugins_dir, "hr_side_effect.py", source)

    registry.load_file(path)

    assert not marker.exists()


@pytest.mark.xfail(
    reason=(
        "BUG: load_file imports via SourceFileLoader, which trusts __pycache__ when source mtime "
        "(whole seconds) and size match; a same-size edit within the same second hot-reloads stale code"
    ),
    strict=True,
)
def test_same_size_edit_within_same_second_is_reloaded(
    plugins_dir: Path, registry: PluginRegistry, hot_reload: Any
) -> None:
    path = _write(plugins_dir, "hr_stale.py", _plugin_source("hr_stale", ["phrase one"]))
    stamp = path.stat().st_mtime
    os.utime(path, (stamp, stamp))
    hot_reload.on_created(_event(path))

    _write(plugins_dir, "hr_stale.py", _plugin_source("hr_stale", ["phrase two"]))
    os.utime(path, (stamp, stamp))
    hot_reload.on_modified(_event(path))

    assert registry.match_command("phrase two") == "hr_stale"
