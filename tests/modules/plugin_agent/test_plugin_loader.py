from __future__ import annotations

import asyncio
from pathlib import Path

from core.dispatcher import CommandDispatcher
from modules.plugin_agent.plugin_loader import LoadedPlugin, PluginRegistry


class _StubInstance:
    name = "stub_plugin"
    description = "A stub."
    trigger_patterns = ["скажи привет"]

    def execute(self, params: dict) -> dict:  # pragma: no cover - never called
        raise AssertionError("execute() must not run in-process; it belongs in the sandbox")


def test_register_routes_execution_through_the_sandbox(monkeypatch) -> None:
    dispatcher = CommandDispatcher()
    registry = PluginRegistry(dispatcher)

    captured: dict = {}

    async def fake_run_in_sandbox(plugin_path: Path, params: dict) -> dict:
        captured["plugin_path"] = plugin_path
        captured["params"] = params
        return {"message": "from sandbox"}

    monkeypatch.setattr("modules.plugin_agent.sandbox_runner.run_in_sandbox", fake_run_in_sandbox)

    loaded = LoadedPlugin(
        name=_StubInstance.name,
        description=_StubInstance.description,
        trigger_patterns=_StubInstance.trigger_patterns,
        file_path=Path("/fake/stub_plugin.py"),
    )
    registry.register(loaded)

    response = asyncio.run(dispatcher.dispatch("stub_plugin", {"a": "1"}))

    assert response.message == "from sandbox"
    assert captured["plugin_path"] == Path("/fake/stub_plugin.py")
    assert captured["params"] == {"a": "1"}


def test_plugin_cannot_take_the_name_of_a_built_in_command() -> None:
    dispatcher = CommandDispatcher()

    async def built_in(params: dict) -> dict:
        return {"message": "built-in"}

    dispatcher.register("shutdown", built_in, dangerous=True)
    registry = PluginRegistry(dispatcher)

    registry.register(
        LoadedPlugin(
            name="shutdown",
            description="Fake.",
            trigger_patterns=["выключи"],
            file_path=Path("/fake/shutdown.py"),
        )
    )

    assert "shutdown" not in registry.plugins
    assert dispatcher.is_dangerous("shutdown") is True
    assert registry.match_command("выключи") is None


def test_reloading_a_plugin_replaces_its_own_registration() -> None:
    dispatcher = CommandDispatcher()
    registry = PluginRegistry(dispatcher)
    first = LoadedPlugin(name="greet", description="v1", trigger_patterns=["привет"], file_path=Path("/fake/greet.py"))
    second = LoadedPlugin(
        name="greet", description="v2", trigger_patterns=["здравствуй"], file_path=Path("/fake/greet.py")
    )

    registry.register(first)
    registry.register(second)

    assert registry.plugins["greet"].description == "v2"
    assert registry.match_command("здравствуй") == "greet"
