from __future__ import annotations

import asyncio
from types import SimpleNamespace

from core.dispatcher import CommandDispatcher
from core.models import AssistantState
from core.state import state_manager
from core.voice.flows import screen_actions
from core.voice.flows import turn as turn_module
from core.voice.intent import Command
from core.voice.pipeline import VoiceAssistantLoop
from modules.task_orchestrator import handlers as task_orchestrator_handlers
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


def _dangerous_plan_loop(monkeypatch, steps: tuple[PlanStep, ...], answers: list[str]):
    _patch_no_barge_in(monkeypatch)

    async def fake_build_plan(raw_text, dispatcher):
        return TaskPlan(goal_text=raw_text, steps=steps)

    monkeypatch.setattr(screen_actions.task_orchestrator_service_layer, "build_plan", fake_build_plan)
    monkeypatch.setattr(screen_actions.task_orchestrator_announce, "describe_plan", lambda plan, lang: "Выполняю план.")

    executed: list[str] = []

    def make_handler(name: str):
        async def handler(params: dict) -> dict:
            executed.append(name)
            return {"message": f"{name} выполнено."}

        return handler

    dispatcher = CommandDispatcher()
    dispatcher.register("open_app", make_handler("open_app"), dangerous=False)
    dispatcher.register("list_windows", make_handler("list_windows"), dangerous=False)
    dispatcher.register("delete_folder", make_handler("delete_folder"), dangerous=True)
    dispatcher.register("shutdown", make_handler("shutdown"), dangerous=True)
    task_orchestrator_handlers.register_commands(dispatcher)
    loop = _make_loop(dispatcher)

    spoken: list[str] = []
    monkeypatch.setattr(loop, "_speak_safely", lambda tts, text, language: spoken.append(text) or False)
    monkeypatch.setattr(turn_module.audio_io, "record_confirmation", lambda settings, stop_event: answers.pop(0))
    stt = SimpleNamespace(transcribe=lambda audio: SimpleNamespace(text=audio))
    turn = loop._build_turn(stt, None, "ru", "ru")
    command = Command(name="run_task_plan", params={"raw_text": "сделай всё"})
    return turn, command, executed, spoken


def test_task_plan_does_not_delete_a_folder_without_a_yes(monkeypatch) -> None:
    steps = (
        PlanStep(command="open_app", params={"target": "calculator"}),
        PlanStep(command="delete_folder", params={"path": "/home/user/docs"}),
        PlanStep(command="list_windows", params={}),
    )
    turn, command, executed, spoken = _dangerous_plan_loop(monkeypatch, steps, ["нет"])

    result, interrupted = screen_actions.perform_task_plan(command, turn)

    assert (result, interrupted) == (None, False)
    assert executed == ["open_app"]
    assert spoken == [
        "Выполняю план.",
        "Безвозвратно удалить «/home/user/docs»? Скажите «да» или «нет».",
        "Хорошо, этот шаг и остаток плана не выполняю.",
    ]


def test_task_plan_does_not_shut_down_on_silence(monkeypatch) -> None:
    steps = (PlanStep(command="shutdown", params={}), PlanStep(command="list_windows", params={}))
    turn, command, executed, spoken = _dangerous_plan_loop(monkeypatch, steps, [""])

    screen_actions.perform_task_plan(command, turn)

    assert executed == []
    assert spoken[1] == "Выключить компьютер? Скажите «да» или «нет»."


def test_task_plan_runs_dangerous_steps_after_a_yes_and_resumes(monkeypatch) -> None:
    steps = (
        PlanStep(command="open_app", params={"target": "calculator"}),
        PlanStep(command="delete_folder", params={"path": "/home/user/docs"}),
        PlanStep(command="list_windows", params={}),
        PlanStep(command="shutdown", params={}),
    )
    turn, command, executed, spoken = _dangerous_plan_loop(monkeypatch, steps, ["да", "да"])

    result, interrupted = screen_actions.perform_task_plan(command, turn)

    assert (result, interrupted) == (None, False)
    assert executed == ["open_app", "delete_folder", "list_windows", "shutdown"]
    assert spoken[-1] == "shutdown выполнено."


def test_task_plan_stops_on_a_second_refusal_after_a_first_yes(monkeypatch) -> None:
    steps = (
        PlanStep(command="delete_folder", params={"path": "/tmp/x"}),
        PlanStep(command="list_windows", params={}),
        PlanStep(command="shutdown", params={}),
    )
    turn, command, executed, spoken = _dangerous_plan_loop(monkeypatch, steps, ["да", "нет"])

    screen_actions.perform_task_plan(command, turn)

    assert executed == ["delete_folder", "list_windows"]
    assert spoken[-1] == "Хорошо, этот шаг и остаток плана не выполняю."


def test_state_is_processing_while_a_confirmed_step_runs(monkeypatch) -> None:
    steps = (PlanStep(command="shutdown", params={}),)
    turn, command, _executed, _spoken = _dangerous_plan_loop(monkeypatch, steps, ["да"])
    states: list[AssistantState] = []
    original = turn.dispatch_announced

    def observed(name: str, params: dict):
        if name == "shutdown":
            states.append(state_manager.state)
        return original(name, params)

    monkeypatch.setattr(type(turn), "dispatch_announced", lambda self, name, params: observed(name, params))

    screen_actions.perform_task_plan(command, turn)

    assert states == [AssistantState.PROCESSING]
