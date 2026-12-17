from __future__ import annotations

import asyncio

from core.dispatcher import CommandDispatcher
from core.voice.flows import screen_actions
from core.voice.flows import turn as turn_module
from core.voice.intent import Command
from core.voice.pipeline import VoiceAssistantLoop
from modules.task_orchestrator.domain import PlanStep, TaskPlan


def _make_loop(dispatcher: CommandDispatcher | None = None) -> VoiceAssistantLoop:
    return VoiceAssistantLoop(dispatcher or CommandDispatcher())


def _run_coro_directly(coro, barge_in, language):
    return asyncio.run(coro)


def _patch_no_barge_in(monkeypatch) -> None:
    monkeypatch.setattr(turn_module, "run_cancellable", _run_coro_directly)


_PLAN = TaskPlan(
    goal_text="открой калькулятор и покажи окна",
    steps=(PlanStep(command="open_app", params={"target": "calculator"}), PlanStep(command="list_windows", params={})),
)


def test_resolve_task_plan_dispatches_and_confirms_after_announcing(monkeypatch) -> None:
    _patch_no_barge_in(monkeypatch)

    async def fake_build_plan(raw_text, dispatcher):
        assert raw_text == "открой калькулятор и покажи окна"
        return _PLAN

    monkeypatch.setattr(screen_actions.task_orchestrator_service_layer, "build_plan", fake_build_plan)
    monkeypatch.setattr(
        screen_actions.task_orchestrator_announce, "describe_plan", lambda plan, lang: "Выполняю два шага."
    )

    executed: list[dict] = []

    async def handler(params: dict) -> dict:
        executed.append(params)
        return {"message": "Готово, всё выполнено."}

    dispatcher = CommandDispatcher()
    dispatcher.register("run_task_plan", handler, dangerous=True, description="")
    loop = _make_loop(dispatcher)

    spoken: list[str] = []
    monkeypatch.setattr(loop, "_speak_safely", lambda tts, text, language: spoken.append(text) or False)

    command = Command(name="run_task_plan", params={"raw_text": "открой калькулятор и покажи окна"})

    result, interrupted = screen_actions.perform_task_plan(command, loop._build_turn(None, None, "ru", "ru"))

    assert result is None
    assert interrupted is False
    assert spoken == ["Выполняю два шага.", "Готово, всё выполнено."]
    assert executed == [
        {
            "steps": [
                {"command": "open_app", "params": {"target": "calculator"}},
                {"command": "list_windows", "params": {}},
            ],
            "announcement": "Выполняю два шага.",
        }
    ]


def test_resolve_task_plan_does_not_dispatch_when_announcement_is_interrupted(monkeypatch) -> None:
    _patch_no_barge_in(monkeypatch)

    async def fake_build_plan(raw_text, dispatcher):
        return _PLAN

    monkeypatch.setattr(screen_actions.task_orchestrator_service_layer, "build_plan", fake_build_plan)
    monkeypatch.setattr(
        screen_actions.task_orchestrator_announce, "describe_plan", lambda plan, lang: "Выполняю два шага."
    )

    executed: list[dict] = []

    async def handler(params: dict) -> dict:
        executed.append(params)
        return {"message": "Готово."}

    dispatcher = CommandDispatcher()
    dispatcher.register("run_task_plan", handler, dangerous=True, description="")
    loop = _make_loop(dispatcher)

    monkeypatch.setattr(loop, "_speak_safely", lambda tts, text, language: True)

    command = Command(name="run_task_plan", params={"raw_text": "открой калькулятор и покажи окна"})

    result, interrupted = screen_actions.perform_task_plan(command, loop._build_turn(None, None, "ru", "ru"))

    assert result is None
    assert interrupted is True
    assert executed == []


def test_resolve_task_plan_gives_up_when_planning_finds_nothing(monkeypatch) -> None:
    _patch_no_barge_in(monkeypatch)

    async def fake_build_plan(raw_text, dispatcher):
        return None

    monkeypatch.setattr(screen_actions.task_orchestrator_service_layer, "build_plan", fake_build_plan)

    dispatcher = CommandDispatcher()
    loop = _make_loop(dispatcher)
    monkeypatch.setattr(loop, "_speak_safely", lambda tts, text, language: False)

    command = Command(name="run_task_plan", params={"raw_text": "бессвязная фраза"})

    result, interrupted = screen_actions.perform_task_plan(command, loop._build_turn(None, None, "ru", "ru"))

    assert result is None
    assert interrupted is False


def test_resolve_task_plan_gives_up_when_plan_has_no_steps(monkeypatch) -> None:
    _patch_no_barge_in(monkeypatch)

    async def fake_build_plan(raw_text, dispatcher):
        return TaskPlan(goal_text=raw_text, steps=())

    monkeypatch.setattr(screen_actions.task_orchestrator_service_layer, "build_plan", fake_build_plan)

    dispatcher = CommandDispatcher()
    loop = _make_loop(dispatcher)
    monkeypatch.setattr(loop, "_speak_safely", lambda tts, text, language: False)

    command = Command(name="run_task_plan", params={"raw_text": "невыполнимая задача"})

    result, interrupted = screen_actions.perform_task_plan(command, loop._build_turn(None, None, "ru", "ru"))

    assert result is None
    assert interrupted is False
