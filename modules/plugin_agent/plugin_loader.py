from __future__ import annotations

import ast
import importlib.util
import re
import shutil
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.config import BASE_DIR, DATA_DIR
from core.dispatcher import CommandDispatcher
from core.logger import get_logger
from modules.plugin_agent.plugin_interface import validate_plugin

logger = get_logger(__name__)

# modules/plugins/ (source tree) ships the built-in plugins but, in a
# packaged build, lives on a read-only mount (e.g. an AppImage's squashfs)
# — approved/pending AI-generated plugins need a writable location, so the
# registry actually reads/writes/watches DATA_DIR instead. _seed_bundled_plugins
# below copies the source-tree defaults in on first run.
_BUNDLED_PLUGINS_DIR = BASE_DIR / "modules" / "plugins"
PLUGINS_DIR = DATA_DIR / "plugins"
PENDING_DIR = PLUGINS_DIR / "_pending"
PLUGINS_DIR.mkdir(parents=True, exist_ok=True)
PENDING_DIR.mkdir(parents=True, exist_ok=True)


def _seed_bundled_plugins() -> None:
    if not _BUNDLED_PLUGINS_DIR.is_dir():
        return
    for path in _BUNDLED_PLUGINS_DIR.glob("*.py"):
        if path.name.startswith("_"):
            continue
        dest = PLUGINS_DIR / path.name
        if not dest.exists():
            shutil.copy2(path, dest)


_seed_bundled_plugins()

# Plugins are never allowed direct access to secrets storage, no matter what
# an AI-generated file claims to do. Enforced here (not just at review time)
# so a plugin approved without careful reading still can't load.
_FORBIDDEN_IMPORTS: tuple[str, ...] = (
    "keyring",
    "secretstorage",
    "modules.password_manager",
    "core.secret_store",
    "core.bridge_auth",
    "core.browser_cookie_import",
    "modules.ai_bridge.providers.keys",
    "modules.spotify_control.token_store",
    "modules.english_learning.credentials",
    "modules.user_profile.crypto",
    "modules.gmail.login",
    "modules.gmail.client",
    "modules.telegram_userbot.login",
    "modules.telegram_userbot.client_manager",
    "importlib",
    "builtins",
)
_FORBIDDEN_NAMES: frozenset[str] = frozenset(
    {
        "__import__",
        "__builtins__",
        "__loader__",
        "__spec__",
        "exec",
        "eval",
        "compile",
        "globals",
        "vars",
    }
)
_FORBIDDEN_ATTRIBUTES: frozenset[str] = frozenset(
    {
        "__import__",
        "__builtins__",
        "__loader__",
        "__spec__",
        "__globals__",
        "__subclasses__",
        "__code__",
    }
)


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _forbidden_module(name: str) -> bool:
    return any(name == forbidden or name.startswith(forbidden + ".") for forbidden in _FORBIDDEN_IMPORTS)


def _forbidden_node(node: ast.AST) -> str | None:
    if isinstance(node, ast.Import):
        for alias in node.names:
            if _forbidden_module(alias.name):
                return alias.name
    elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
        if _forbidden_module(node.module):
            return node.module
        if node.module == "sys" and any(alias.name == "modules" for alias in node.names):
            return "sys.modules"
        for alias in node.names:
            qualified: str = f"{node.module}.{alias.name}"
            if _forbidden_module(qualified):
                return qualified
    elif isinstance(node, ast.Name) and node.id in _FORBIDDEN_NAMES:
        return node.id
    elif isinstance(node, ast.Attribute):
        if node.attr in _FORBIDDEN_ATTRIBUTES:
            return node.attr
        if node.attr == "modules" and isinstance(node.value, ast.Name) and node.value.id == "sys":
            return "sys.modules"
    elif isinstance(node, ast.Constant) and isinstance(node.value, str):
        if node.value in _FORBIDDEN_ATTRIBUTES:
            return node.value
    return None


def find_forbidden_import(source: str) -> str | None:
    """Not underscore-prefixed: also re-run inside the sandboxed subprocess
    (see modules/plugin_agent/sandbox_runner.py's _main) as a defense-in-
    depth re-check right before a plugin actually executes, not just at
    load time."""
    try:
        tree = ast.parse(source)
    except SyntaxError as unparseable_source:
        logger.debug("Could not parse plugin source for import scan: %s", unparseable_source, exc_info=True)
        return None
    for node in ast.walk(tree):
        forbidden: str | None = _forbidden_node(node)
        if forbidden:
            return forbidden
    return None


@dataclass
class LoadedPlugin:
    name: str
    description: str
    trigger_patterns: list[str]
    instance: Any
    module_name: str
    file_path: Path


class PluginRegistry:
    def __init__(self, dispatcher: CommandDispatcher) -> None:
        self._dispatcher = dispatcher
        self._plugins: dict[str, LoadedPlugin] = {}
        self._trigger_index: dict[str, str] = {}
        self._lock = threading.Lock()

    @property
    def plugins(self) -> dict[str, LoadedPlugin]:
        with self._lock:
            return dict(self._plugins)

    @staticmethod
    def _make_handler(file_path: Path):
        async def _handler(params: dict[str, Any]) -> dict[str, Any]:
            # Imported here, not at module level: modules/plugin_agent/sandbox_runner.py
            # is also run directly via `python -m modules.plugin_agent.sandbox_runner`
            # (see that module's __main__ block) inside the sandboxed
            # subprocess this spawns. Importing it eagerly at this module's
            # top level would make `modules.plugin_agent`'s own __init__.py
            # (which imports this file) transitively import sandbox_runner
            # under its normal dotted name *before* runpy's -m machinery
            # gets to execute it as __main__ in the subprocess — Python then
            # ends up with two separate module objects for the same file and
            # prints a "found in sys.modules ... prior to execution" warning.
            # A deferred import here sidesteps that entirely.
            #
            # Runs in a fresh subprocess, not in-process — see
            # sandbox_runner.py's own module docstring for why: this is
            # AI-generated code that a human has approved (see
            # modules/plugin_agent/handlers.py's approve/reject flow), but
            # approval isn't the same as trust — a subprocess boundary with
            # a timeout, a throwaway cwd, and an env-var allowlist limits
            # what a buggy or overreaching plugin can actually do once it
            # runs, well beyond the forbidden-import check alone.
            from modules.plugin_agent import sandbox_runner

            return await sandbox_runner.run_in_sandbox(file_path, params)

        return _handler

    def load_file(self, path: Path) -> LoadedPlugin | None:
        if path.parent != PLUGINS_DIR or path.suffix != ".py" or path.name.startswith("_"):
            return None

        try:
            source = path.read_text(encoding="utf-8")
        except OSError as exc:
            logger.error("Could not read plugin file %s: %s", path, exc)
            return None

        forbidden = find_forbidden_import(source)
        if forbidden:
            logger.error(
                "Refusing to load plugin '%s': forbidden import '%s' (plugins may "
                "never access secrets storage or load code dynamically)",
                path.name,
                forbidden,
            )
            return None

        module_name = f"modules.plugins._loaded.{path.stem}"
        try:
            spec = importlib.util.spec_from_file_location(module_name, path)
            if spec is None:
                raise ImportError(f"Could not build import spec for {path}")
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            exec(compile(source, str(path), "exec"), module.__dict__)
        except Exception:
            logger.exception("Failed to import plugin '%s'", path.name)
            sys.modules.pop(module_name, None)
            return None

        instance = getattr(module, "plugin", None)
        if instance is None:
            logger.error(
                "Plugin file '%s' does not define a module-level 'plugin' instance", path.name
            )
            sys.modules.pop(module_name, None)
            return None

        errors = validate_plugin(instance)
        if errors:
            logger.error("Plugin '%s' failed interface validation: %s", path.name, errors)
            sys.modules.pop(module_name, None)
            return None

        return LoadedPlugin(
            name=instance.name,
            description=instance.description,
            trigger_patterns=list(instance.trigger_patterns),
            instance=instance,
            module_name=module_name,
            file_path=path,
        )

    def register(self, loaded: LoadedPlugin) -> None:
        with self._lock:
            if loaded.name in self._plugins:
                self._unlock_unregister(loaded.name)
            self._dispatcher.unregister(loaded.name)
            self._dispatcher.register(
                loaded.name,
                self._make_handler(loaded.file_path),
                dangerous=False,
                description=loaded.description,
            )
            self._plugins[loaded.name] = loaded
            for pattern in loaded.trigger_patterns:
                self._trigger_index[_normalize(pattern)] = loaded.name
        logger.info(
            "Registered plugin '%s' (%d trigger patterns) from %s",
            loaded.name,
            len(loaded.trigger_patterns),
            loaded.file_path.name,
        )

    def _unlock_unregister(self, name: str) -> None:
        # Caller already holds self._lock.
        loaded = self._plugins.pop(name, None)
        self._dispatcher.unregister(name)
        if loaded:
            for pattern in loaded.trigger_patterns:
                if self._trigger_index.get(_normalize(pattern)) == name:
                    del self._trigger_index[_normalize(pattern)]
            sys.modules.pop(loaded.module_name, None)

    def unregister(self, name: str) -> None:
        with self._lock:
            self._unlock_unregister(name)

    def unregister_by_path(self, path: Path) -> None:
        with self._lock:
            name = next(
                (n for n, p in self._plugins.items() if p.file_path == path), None
            )
        if name:
            self.unregister(name)
            logger.info("Unregistered plugin '%s' after file removal: %s", name, path.name)

    def load_all(self) -> None:
        for path in sorted(PLUGINS_DIR.glob("*.py")):
            loaded = self.load_file(path)
            if loaded:
                self.register(loaded)

    def reload_file(self, path: Path) -> None:
        loaded = self.load_file(path)
        if loaded:
            self.register(loaded)

    def match_command(self, text: str) -> str | None:
        normalized = _normalize(text)
        if not normalized:
            return None
        with self._lock:
            if normalized in self._trigger_index:
                return self._trigger_index[normalized]
            for pattern, name in self._trigger_index.items():
                if pattern and pattern in normalized:
                    return name
        return None


_registry: PluginRegistry | None = None


def get_registry() -> PluginRegistry:
    if _registry is None:
        raise RuntimeError("Реестр плагинов ещё не инициализирован — сначала вызовите init_plugin_loader().")
    return _registry


def init_plugin_loader(dispatcher: CommandDispatcher) -> PluginRegistry:
    global _registry
    _registry = PluginRegistry(dispatcher)
    _registry.load_all()
    return _registry


def match_command(text: str) -> str | None:
    if _registry is None:
        return None
    return _registry.match_command(text)


def start_hot_reload() -> Any | None:
    try:
        from watchdog.events import FileSystemEvent, FileSystemEventHandler
        from watchdog.observers import Observer
    except ImportError:
        logger.warning(
            "watchdog is not installed; plugin hot-reload disabled. "
            "Install it with: pip install watchdog"
        )
        return None

    registry = get_registry()

    class _Handler(FileSystemEventHandler):
        def on_created(self, event: FileSystemEvent) -> None:
            self._maybe_reload(event)

        def on_modified(self, event: FileSystemEvent) -> None:
            self._maybe_reload(event)

        def on_moved(self, event: FileSystemEvent) -> None:
            self._maybe_reload(event)

        def on_deleted(self, event: FileSystemEvent) -> None:
            if event.is_directory:
                return
            path = Path(event.src_path)
            if path.parent == PLUGINS_DIR and path.suffix == ".py":
                registry.unregister_by_path(path)

        def _maybe_reload(self, event: FileSystemEvent) -> None:
            if event.is_directory:
                return
            path = Path(event.src_path)
            if path.parent != PLUGINS_DIR or path.suffix != ".py" or path.name.startswith("_"):
                return
            # Editors write files in bursts (truncate, then write content);
            # a short debounce avoids importing a half-written file.
            time.sleep(0.15)
            registry.reload_file(path)

    observer = Observer()
    observer.schedule(_Handler(), str(PLUGINS_DIR), recursive=False)
    observer.daemon = True
    observer.start()
    logger.info("Plugin hot-reload watcher started on %s", PLUGINS_DIR)
    return observer
