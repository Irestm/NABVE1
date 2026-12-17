from __future__ import annotations

import sys
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from core.dispatcher import CommandDispatcher
from core.models import CommandStatus
from modules.plugin_agent import git_safety, handlers, hot_reload, plugin_loader
from modules.plugin_agent.domain import GapCandidate, GapCandidateStatus
from modules.plugin_agent.plugin_loader import PluginRegistry
from modules.plugin_agent.uow import PluginAgentUnitOfWork

_LOADED_PREFIX = "modules.plugins._loaded."


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, Any]]:
    db_path = tmp_path / "plugin_agent.db"
    plugins_dir = tmp_path / "plugins"
    pending_dir = tmp_path / "pending"
    plugins_dir.mkdir()
    pending_dir.mkdir()
    dispatcher = CommandDispatcher()
    registry = PluginRegistry(dispatcher)
    committed: list[Path] = []
    monkeypatch.setattr(plugin_loader, "PLUGINS_DIR", plugins_dir)
    monkeypatch.setattr(handlers, "PLUGINS_DIR", plugins_dir)
    monkeypatch.setattr(handlers, "PluginAgentUnitOfWork", lambda: PluginAgentUnitOfWork(db_path))
    monkeypatch.setattr(handlers, "get_registry", lambda: registry)
    monkeypatch.setattr(git_safety, "commit_enabled_plugin", committed.append)
    before = {name for name in sys.modules if name.startswith(_LOADED_PREFIX)}
    yield {
        "db_path": db_path,
        "plugins_dir": plugins_dir,
        "pending_dir": pending_dir,
        "registry": registry,
        "dispatcher": dispatcher,
        "committed": committed,
    }
    for name in [n for n in sys.modules if n.startswith(_LOADED_PREFIX) and n not in before]:
        sys.modules.pop(name, None)


def _add_candidate(
    db_path: Path,
    text: str,
    status: GapCandidateStatus,
    *,
    plugin_path: Path | None = None,
    flags: list[str] | None = None,
    last_seen: datetime | None = None,
) -> int:
    now = last_seen or datetime.now(UTC)
    candidate = GapCandidate(
        representative_text=text,
        status=status,
        created_at=now,
        last_seen=now,
        generated_plugin_name=plugin_path.stem if plugin_path else None,
        generated_plugin_path=str(plugin_path) if plugin_path else None,
        safety_flags=flags or [],
    )
    with PluginAgentUnitOfWork(db_path) as uow:
        candidate_id = uow.candidates.add(candidate)
        candidate.id = candidate_id
        uow.candidates.update(candidate)
        uow.commit()
    return candidate_id


def _get(db_path: Path, candidate_id: int) -> GapCandidate:
    with PluginAgentUnitOfWork(db_path) as uow:
        candidate = uow.candidates.get(candidate_id)
    assert candidate is not None
    return candidate


def _plugin_file(directory: Path, stem: str, triggers: list[str], prelude: str = "") -> Path:
    path = directory / f"{stem}.py"
    path.write_text(
        prelude + "class _P:\n"
        f"    name = {stem!r}\n"
        "    description = 'сгенерированный'\n"
        f"    trigger_patterns = {triggers!r}\n"
        "    def execute(self, params):\n"
        "        return {}\n"
        "plugin = _P()\n",
        encoding="utf-8",
    )
    return path


async def test_list_suggestions_returns_reviewable_candidates_newest_first(env: dict[str, Any]) -> None:
    db_path = env["db_path"]
    old = datetime.now(UTC) - timedelta(hours=2)
    first = _add_candidate(db_path, "старое", GapCandidateStatus.PENDING_REVIEW, last_seen=old)
    second = _add_candidate(db_path, "новое", GapCandidateStatus.REQUIRES_REVIEW, flags=["Опасный вызов: eval"])
    _add_candidate(db_path, "собираем", GapCandidateStatus.COLLECTING)
    _add_candidate(db_path, "включено", GapCandidateStatus.ENABLED)
    _add_candidate(db_path, "отклонено", GapCandidateStatus.DISMISSED)

    result = await handlers._handle_list_suggestions({})

    suggestions = result["suggestions"]
    assert [s["id"] for s in suggestions] == [second, first]
    assert suggestions[0]["requires_manual_review"] is True
    assert suggestions[0]["safety_flags"] == ["Опасный вызов: eval"]
    assert suggestions[1]["requires_manual_review"] is False
    assert "новое" in suggestions[0]["message"]


@pytest.mark.parametrize(
    "handler_name",
    ["_handle_get_code", "_handle_approve", "_handle_reject"],
)
async def test_handlers_require_suggestion_id(env: dict[str, Any], handler_name: str) -> None:
    handler = getattr(handlers, handler_name)

    with pytest.raises(ValueError, match="идентификатор"):
        await handler({})


async def test_get_code_returns_generated_source(env: dict[str, Any]) -> None:
    path = _plugin_file(env["pending_dir"], "gen_code", ["код"])
    candidate_id = _add_candidate(env["db_path"], "код", GapCandidateStatus.PENDING_REVIEW, plugin_path=path)

    result = await handlers._handle_get_code({"suggestion_id": str(candidate_id)})

    assert result["code"] == path.read_text(encoding="utf-8")


async def test_get_code_for_unknown_or_missing_file_raises(env: dict[str, Any]) -> None:
    gone = env["pending_dir"] / "gone.py"
    candidate_id = _add_candidate(env["db_path"], "нет", GapCandidateStatus.PENDING_REVIEW, plugin_path=gone)

    with pytest.raises(ValueError):
        await handlers._handle_get_code({"suggestion_id": 999})
    with pytest.raises(ValueError, match="больше не существует"):
        await handlers._handle_get_code({"suggestion_id": candidate_id})


async def test_approve_enables_registers_and_commits_plugin(env: dict[str, Any]) -> None:
    path = _plugin_file(env["pending_dir"], "gen_approve", ["одобри меня"])
    candidate_id = _add_candidate(env["db_path"], "одобри", GapCandidateStatus.PENDING_REVIEW, plugin_path=path)

    result = await handlers._handle_approve({"suggestion_id": candidate_id})

    destination = env["plugins_dir"] / "gen_approve.py"
    assert result == {"suggestion_id": candidate_id, "enabled_command": "gen_approve"}
    assert destination.is_file()
    assert not path.exists()
    assert env["committed"] == [destination]
    assert env["registry"].match_command("одобри меня") == "gen_approve"
    assert env["dispatcher"].is_registered("gen_approve")
    assert _get(env["db_path"], candidate_id).status == GapCandidateStatus.ENABLED


async def test_approve_forbidden_plugin_fails_and_is_not_committed(env: dict[str, Any]) -> None:
    path = _plugin_file(env["pending_dir"], "gen_evil", ["зло"], prelude="import keyring\n")
    candidate_id = _add_candidate(env["db_path"], "зло", GapCandidateStatus.REQUIRES_REVIEW, plugin_path=path)

    with pytest.raises(ValueError, match="не прошёл проверку"):
        await handlers._handle_approve({"suggestion_id": candidate_id})

    assert env["committed"] == []
    assert not (env["plugins_dir"] / "gen_evil.py").exists()
    assert not env["dispatcher"].is_registered("gen_evil")
    assert _get(env["db_path"], candidate_id).status == GapCandidateStatus.GENERATION_FAILED


async def test_reject_dismisses_and_deletes_file(env: dict[str, Any]) -> None:
    path = _plugin_file(env["pending_dir"], "gen_reject", ["нет"])
    candidate_id = _add_candidate(env["db_path"], "нет", GapCandidateStatus.PENDING_REVIEW, plugin_path=path)

    result = await handlers._handle_reject({"suggestion_id": candidate_id})

    assert result == {"suggestion_id": candidate_id}
    assert not path.exists()
    assert _get(env["db_path"], candidate_id).status == GapCandidateStatus.DISMISSED


async def test_reject_unknown_candidate_raises(env: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="Неизвестное"):
        await handlers._handle_reject({"suggestion_id": 12345})


async def test_claude_cli_handlers_delegate(monkeypatch: pytest.MonkeyPatch) -> None:
    logins: list[bool] = []
    monkeypatch.setattr(handlers, "get_claude_auth_status", lambda: {"loggedIn": True})
    monkeypatch.setattr(handlers, "start_claude_login", lambda: logins.append(True))

    assert await handlers._handle_claude_cli_status({}) == {"loggedIn": True}
    result = await handlers._handle_claude_cli_login({})

    assert logins == [True]
    assert "браузере" in result["message"]


class _FakeObserver:
    def __init__(self) -> None:
        self.stopped = False
        self.joined = False

    def stop(self) -> None:
        self.stopped = True

    def is_alive(self) -> bool:
        return not self.stopped

    def join(self, timeout: float | None = None) -> None:
        self.joined = True


def test_hot_reloader_starts_once_and_joins_observer_on_stop(monkeypatch: pytest.MonkeyPatch) -> None:
    observers: list[_FakeObserver] = []

    def _start() -> _FakeObserver:
        observers.append(_FakeObserver())
        return observers[-1]

    monkeypatch.setattr(hot_reload, "start_hot_reload", _start)
    reloader = hot_reload.PluginHotReloader()
    reloader.stop()

    reloader.start()
    reloader.start()
    assert len(observers) == 1
    assert reloader.is_running and reloader.last_error is None

    observers[0].stopped = True
    assert reloader.last_error == "ObserverExited"

    reloader.stop()
    assert observers[0].joined
    assert not reloader.is_running and reloader.last_error is None


def test_register_commands_initialises_loader_without_starting_threads(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(handlers, "init_plugin_loader", lambda dispatcher: calls.append("init"))
    dispatcher = CommandDispatcher()

    handlers.register_commands(dispatcher)

    names = {c.name for c in dispatcher.list_commands()}
    assert {
        "plugin_agent_list_suggestions",
        "plugin_agent_get_code",
        "plugin_agent_approve",
        "plugin_agent_reject",
        "claude_cli_status",
        "claude_cli_login",
    } <= names
    assert not any(dispatcher.is_dangerous(name) for name in names)
    assert calls == ["init"]


async def test_dispatcher_turns_approve_error_into_failed_response(
    env: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    dispatcher = CommandDispatcher()
    dispatcher.register("plugin_agent_approve", handlers._handle_approve)

    response = await dispatcher.dispatch("plugin_agent_approve", {"suggestion_id": 4242})

    assert response.status == CommandStatus.FAILED
    assert "4242" in response.message
