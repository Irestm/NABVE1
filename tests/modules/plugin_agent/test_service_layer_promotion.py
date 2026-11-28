from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

import pytest

from core.dispatcher import CommandDispatcher
from core.message_bus import MessageBus
from modules.plugin_agent import plugin_generator, plugin_loader, service_layer
from modules.plugin_agent.domain import OCCURRENCE_THRESHOLD, GapCandidate, GapCandidateStatus
from modules.plugin_agent.events import PluginCandidateReadyForReview
from modules.plugin_agent.plugin_generator import GenerationResult, SafetyReport
from modules.plugin_agent.plugin_loader import PluginRegistry
from modules.plugin_agent.uow import PluginAgentUnitOfWork

_LOADED_PREFIX = "modules.plugins._loaded."


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, Any]]:
    plugins_dir = tmp_path / "plugins"
    pending_dir = tmp_path / "pending"
    plugins_dir.mkdir()
    pending_dir.mkdir()
    monkeypatch.setattr(plugin_loader, "PLUGINS_DIR", plugins_dir)
    dispatcher = CommandDispatcher()
    before = {name for name in sys.modules if name.startswith(_LOADED_PREFIX)}
    yield {
        "db_path": tmp_path / "assistant.db",
        "plugins_dir": plugins_dir,
        "pending_dir": pending_dir,
        "dispatcher": dispatcher,
        "registry": PluginRegistry(dispatcher),
    }
    for name in [n for n in sys.modules if n.startswith(_LOADED_PREFIX) and n not in before]:
        sys.modules.pop(name, None)


def _uow(world: dict[str, Any]) -> PluginAgentUnitOfWork:
    return PluginAgentUnitOfWork(world["db_path"])


def _write_plugin(directory: Path, stem: str, triggers: list[str], prelude: str = "") -> Path:
    path = directory / f"{stem}.py"
    path.write_text(
        prelude
        + "class _P:\n"
        f"    name = {stem!r}\n"
        "    description = 'автоплагин'\n"
        f"    trigger_patterns = {triggers!r}\n"
        "    def execute(self, params):\n"
        "        return {'message': 'ok'}\n"
        "plugin = _P()\n",
        encoding="utf-8",
    )
    return path


def _add(
    world: dict[str, Any],
    status: GapCandidateStatus,
    plugin_path: Path | None,
    last_seen: datetime | None = None,
) -> int:
    now = last_seen or datetime.now(timezone.utc)
    candidate = GapCandidate(
        representative_text="покажи аптайм",
        status=status,
        created_at=now,
        last_seen=now,
        generated_plugin_path=str(plugin_path) if plugin_path else None,
    )
    with _uow(world) as uow:
        candidate_id = uow.candidates.add(candidate)
        candidate.id = candidate_id
        uow.candidates.update(candidate)
        uow.commit()
    return candidate_id


def _status(world: dict[str, Any], candidate_id: int) -> GapCandidate:
    candidate = service_layer.get_candidate(_uow(world), candidate_id)
    assert candidate is not None
    return candidate


def _stub_generator(monkeypatch: pytest.MonkeyPatch, result: GenerationResult) -> list[dict[str, Any]]:
    payloads: list[dict[str, Any]] = []

    def _generate(payload: dict[str, Any]) -> GenerationResult:
        payloads.append(payload)
        return result

    monkeypatch.setattr(plugin_generator, "generate_plugin_for_candidate", _generate)
    return payloads


async def test_full_lifecycle_from_repeated_question_to_enabled_plugin(
    world: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    results = [service_layer.record_question(_uow(world), "покажи аптайм системы") for _ in range(OCCURRENCE_THRESHOLD)]
    candidate_id = results[-1].candidate_id
    assert [r.promoted for r in results] == [False] * (OCCURRENCE_THRESHOLD - 1) + [True]
    assert _status(world, candidate_id).status == GapCandidateStatus.READY_FOR_GENERATION

    pending = _write_plugin(world["pending_dir"], "show_uptime", ["покажи аптайм системы"])
    payloads = _stub_generator(
        monkeypatch,
        GenerationResult(success=True, plugin_path=pending, plugin_name="show_uptime", safety_report=SafetyReport()),
    )
    bus = MessageBus()
    events: list[PluginCandidateReadyForReview] = []

    async def _collect(event: PluginCandidateReadyForReview) -> None:
        events.append(event)

    bus.subscribe(PluginCandidateReadyForReview, _collect)

    await service_layer.process_next_ready_candidate(_uow(world), bus)

    assert payloads == [{"id": candidate_id, "representative_text": "покажи аптайм системы"}]
    reviewed = _status(world, candidate_id)
    assert reviewed.status == GapCandidateStatus.PENDING_REVIEW
    assert reviewed.generated_plugin_path == str(pending)
    assert [e.candidate_id for e in events] == [candidate_id]

    name, destination = service_layer.approve(_uow(world), candidate_id, world["registry"], world["plugins_dir"])

    assert name == "show_uptime"
    assert destination == world["plugins_dir"] / "show_uptime.py"
    assert destination.is_file() and not pending.exists()
    enabled = _status(world, candidate_id)
    assert enabled.status == GapCandidateStatus.ENABLED
    assert enabled.generated_plugin_path == str(destination)
    assert world["registry"].match_command("покажи аптайм системы") == "show_uptime"

    assert service_layer.record_question(_uow(world), "покажи аптайм системы").candidate_id != candidate_id


async def test_flagged_generation_goes_to_requires_review_and_stays_open(
    world: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    candidate_id = _add(world, GapCandidateStatus.READY_FOR_GENERATION, None)
    pending = _write_plugin(world["pending_dir"], "risky", ["рискованно"])
    _stub_generator(
        monkeypatch,
        GenerationResult(
            success=True, plugin_path=pending, plugin_name="risky", safety_report=SafetyReport(flags=["Сетевой модуль: socket"])
        ),
    )

    await service_layer.process_next_ready_candidate(_uow(world), MessageBus())

    candidate = _status(world, candidate_id)
    assert candidate.status == GapCandidateStatus.REQUIRES_REVIEW
    assert candidate.safety_flags == ["Сетевой модуль: socket"]
    assert candidate.generated_plugin_name == "risky"


async def test_generator_crash_marks_candidate_failed(world: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    candidate_id = _add(world, GapCandidateStatus.READY_FOR_GENERATION, None)

    def _crash(payload: dict[str, Any]) -> GenerationResult:
        raise OSError("disk full")

    monkeypatch.setattr(plugin_generator, "generate_plugin_for_candidate", _crash)

    await service_layer.process_next_ready_candidate(_uow(world), MessageBus())

    candidate = _status(world, candidate_id)
    assert candidate.status == GapCandidateStatus.GENERATION_FAILED
    assert "crashed" in (candidate.error or "")


@pytest.mark.xfail(
    reason=(
        "BUG: process_next_ready_candidate docstring promises the oldest ready candidate, but "
        "list_by_status orders by last_seen DESC, so the most recently seen one is generated first"
    ),
    strict=True,
)
async def test_only_oldest_ready_candidate_is_processed_per_tick(
    world: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    now = datetime.now(timezone.utc)
    first = _add(world, GapCandidateStatus.READY_FOR_GENERATION, None, now - timedelta(hours=1))
    second = _add(world, GapCandidateStatus.READY_FOR_GENERATION, None, now)
    payloads = _stub_generator(monkeypatch, GenerationResult(success=False, error="нет"))

    await service_layer.process_next_ready_candidate(_uow(world), MessageBus())

    assert [p["id"] for p in payloads] == [first]
    assert _status(world, second).status == GapCandidateStatus.READY_FOR_GENERATION


async def test_exactly_one_ready_candidate_is_processed_per_tick(
    world: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = {_add(world, GapCandidateStatus.READY_FOR_GENERATION, None) for _ in range(2)}
    payloads = _stub_generator(monkeypatch, GenerationResult(success=False, error="нет"))

    await service_layer.process_next_ready_candidate(_uow(world), MessageBus())

    assert len(payloads) == 1
    untouched = ids - {payloads[0]["id"]}
    assert _status(world, untouched.pop()).status == GapCandidateStatus.READY_FOR_GENERATION
    assert _status(world, payloads[0]["id"]).status == GapCandidateStatus.GENERATION_FAILED


def test_approve_requires_existing_generated_file(world: dict[str, Any]) -> None:
    no_path = _add(world, GapCandidateStatus.PENDING_REVIEW, None)
    missing = _add(world, GapCandidateStatus.PENDING_REVIEW, world["pending_dir"] / "missing.py")

    with pytest.raises(ValueError, match="Не найден"):
        service_layer.approve(_uow(world), 999, world["registry"], world["plugins_dir"])
    with pytest.raises(ValueError, match="Не найден"):
        service_layer.approve(_uow(world), no_path, world["registry"], world["plugins_dir"])
    with pytest.raises(ValueError, match="больше не существует"):
        service_layer.approve(_uow(world), missing, world["registry"], world["plugins_dir"])
    assert _status(world, missing).status == GapCandidateStatus.PENDING_REVIEW


@pytest.mark.parametrize(
    "prelude",
    [
        "import keyring\n",
        "from modules.password_manager.manager import get_password\n",
        "def broken(:\n",
    ],
)
def test_approve_of_invalid_plugin_marks_failed_and_removes_file(world: dict[str, Any], prelude: str) -> None:
    pending = _write_plugin(world["pending_dir"], "bad_plugin", ["плохо"], prelude=prelude)
    candidate_id = _add(world, GapCandidateStatus.REQUIRES_REVIEW, pending)

    with pytest.raises(ValueError, match="не прошёл проверку"):
        service_layer.approve(_uow(world), candidate_id, world["registry"], world["plugins_dir"])

    candidate = _status(world, candidate_id)
    assert candidate.status == GapCandidateStatus.GENERATION_FAILED
    assert candidate.error
    assert not (world["plugins_dir"] / "bad_plugin.py").exists()
    assert not pending.exists()
    assert world["registry"].plugins == {}


def test_reject_then_approve_is_refused(world: dict[str, Any]) -> None:
    pending = _write_plugin(world["pending_dir"], "rejected_plugin", ["отклонено"])
    candidate_id = _add(world, GapCandidateStatus.PENDING_REVIEW, pending)

    service_layer.reject(_uow(world), candidate_id)

    with pytest.raises(ValueError):
        service_layer.approve(_uow(world), candidate_id, world["registry"], world["plugins_dir"])
    assert _status(world, candidate_id).status == GapCandidateStatus.DISMISSED
    assert world["registry"].plugins == {}


def test_old_occurrences_outside_lookback_do_not_promote(world: dict[str, Any]) -> None:
    first = service_layer.record_question(_uow(world), "включи режим фокуса")
    old = datetime.now(timezone.utc) - timedelta(days=30)
    with _uow(world) as uow:
        for _ in range(OCCURRENCE_THRESHOLD):
            uow.candidates.record_event(first.candidate_id, "включи режим фокуса", old)
        uow.commit()

    second = service_layer.record_question(_uow(world), "включи режим фокуса")

    assert second.candidate_id == first.candidate_id
    assert second.occurrence_count == 2
    assert second.promoted is False


def test_list_candidates_filters_by_status(world: dict[str, Any]) -> None:
    pending = _add(world, GapCandidateStatus.PENDING_REVIEW, None)
    _add(world, GapCandidateStatus.COLLECTING, None)

    listed = service_layer.list_candidates(_uow(world), GapCandidateStatus.PENDING_REVIEW)

    assert [c.id for c in listed] == [pending]
    assert len(service_layer.list_candidates(_uow(world))) == 2
