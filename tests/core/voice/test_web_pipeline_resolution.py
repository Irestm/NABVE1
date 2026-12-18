from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime
from types import SimpleNamespace
from typing import Any

import pytest

import core.voice.web_pipeline as web_pipeline
from core.dispatcher import CommandDispatcher
from core.voice.intent import Command
from core.voice.responses import not_understood

Calls = dict[str, list[dict[str, Any]]]


class _Resolution:
    def __init__(self) -> None:
        self.interpret: Command | None = None
        self.plugin: Command | None = None
        self.classifier: Command | None = None
        self.free_text: tuple[Command | None, str | None] = (None, None)
        self.order: list[str] = []


@pytest.fixture
def resolution(monkeypatch: pytest.MonkeyPatch) -> _Resolution:
    state = _Resolution()
    monkeypatch.setattr(web_pipeline.custom_commands_registry, "match", lambda text: None)

    def interpret(text: str, language: str) -> Command | None:
        state.order.append("interpret")
        return state.interpret

    def plugin(text: str) -> Command | None:
        state.order.append("plugin")
        return state.plugin

    def classifier(text: str) -> Command | None:
        state.order.append("classifier")
        return state.classifier

    async def free_text(text: str, commands: Any) -> tuple[Command | None, str | None]:
        state.order.append("ai")
        return state.free_text

    monkeypatch.setattr(web_pipeline, "interpret", interpret)
    monkeypatch.setattr(web_pipeline, "match_plugin_command", plugin)
    monkeypatch.setattr(web_pipeline.command_classifier, "match_system_command", classifier)
    monkeypatch.setattr(web_pipeline.ai_router, "resolve_free_text", free_text)
    return state


def _dispatcher(*names: str, dangerous: tuple[str, ...] = ()) -> tuple[CommandDispatcher, Calls]:
    calls: Calls = {name: [] for name in (*names, *dangerous)}
    dispatcher = CommandDispatcher()

    def make(name: str) -> Callable[[dict[str, Any]], Any]:
        async def handler(params: dict[str, Any]) -> dict[str, Any]:
            calls[name].append(params)
            return {"message": f"{name} ok"}

        return handler

    for name in names:
        dispatcher.register(name, make(name), dangerous=False, description="")
    for name in dangerous:
        dispatcher.register(name, make(name), dangerous=True, description="")
    return dispatcher, calls


def _run(dispatcher: CommandDispatcher, text: str = "сделай что-нибудь") -> tuple[str, str | None, str | None]:
    return asyncio.run(web_pipeline._resolve_and_dispatch(dispatcher, text, "ru", "ru"))


def test_plugin_match_is_used_when_interpret_finds_nothing(resolution: _Resolution) -> None:
    dispatcher, calls = _dispatcher("plugin_cmd")
    resolution.plugin = Command(name="plugin_cmd", params={"x": "1"})

    reply, status, token = _run(dispatcher)

    assert (reply, status, token) == ("plugin_cmd ok", "executed", None)
    assert calls["plugin_cmd"] == [{"x": "1"}]
    assert "classifier" not in resolution.order


def test_local_classifier_runs_before_ai_router(resolution: _Resolution) -> None:
    dispatcher, calls = _dispatcher("volume_up")
    resolution.classifier = Command(name="volume_up", params={})

    reply, status, _token = _run(dispatcher)

    assert status == "executed"
    assert resolution.order[-2:] == ["plugin", "classifier"]
    assert "ai" not in resolution.order
    assert calls["volume_up"] == [{}]


def test_ai_router_text_reply_is_returned_without_dispatch(resolution: _Resolution) -> None:
    dispatcher, _calls = _dispatcher()
    resolution.free_text = (None, "Столица Франции — Париж.")

    reply, status, token = _run(dispatcher, "какая столица франции")

    assert (reply, status, token) == ("Столица Франции — Париж.", None, None)


def test_nothing_resolved_replies_not_understood(resolution: _Resolution) -> None:
    reply, status, token = _run(CommandDispatcher())

    assert (reply, status, token) == (not_understood("ru"), None, None)


def test_failed_handler_reports_failed_status(resolution: _Resolution) -> None:
    dispatcher = CommandDispatcher()

    async def broken(params: dict[str, Any]) -> dict[str, Any]:
        raise RuntimeError("Не удалось открыть «x».")

    resolution.interpret = Command(name="other", params={})
    dispatcher.register("other", broken, dangerous=False, description="")

    reply, status, _token = _run(dispatcher)

    assert status == "failed"
    assert reply == "Не удалось выполнить команду."


def test_schedule_event_with_extracted_details_creates_calendar_event(
    monkeypatch: pytest.MonkeyPatch, resolution: _Resolution
) -> None:
    dispatcher, calls = _dispatcher("calendar_create_event")
    resolution.interpret = Command(name="schedule_event", params={"raw_text": " напомни позвонить маме завтра в 10 "})
    seen: list[str] = []

    async def extract(text: str) -> Any:
        seen.append(text)
        return SimpleNamespace(
            title="Позвонить маме",
            event_time=datetime(2026, 11, 29, 10, 0),
            remind_before_minutes=15,
            recurrence=SimpleNamespace(value="none"),
            category="personal",
            critical=True,
        )

    monkeypatch.setattr(web_pipeline.calendar_extraction, "extract_event", extract)

    _reply, status, _token = _run(dispatcher)

    assert status == "executed"
    assert seen == ["напомни позвонить маме завтра в 10"]
    assert calls["calendar_create_event"] == [
        {
            "title": "Позвонить маме",
            "event_time": "2026-11-29T10:00:00",
            "remind_before_minutes": "15",
            "recurrence": "none",
            "category": "personal",
            "critical": True,
        }
    ]


@pytest.mark.parametrize("outcome", ["none", "error", "blank"])
def test_schedule_event_without_details_replies_not_understood(
    monkeypatch: pytest.MonkeyPatch, resolution: _Resolution, outcome: str
) -> None:
    dispatcher, calls = _dispatcher("calendar_create_event", "schedule_event")
    raw_text = "   " if outcome == "blank" else "напомни мне"
    resolution.interpret = Command(name="schedule_event", params={"raw_text": raw_text})

    async def extract(text: str) -> Any:
        if outcome == "blank":
            pytest.fail("extraction must not run for blank text")
        if outcome == "error":
            raise RuntimeError("AI down")
        return None

    monkeypatch.setattr(web_pipeline.calendar_extraction, "extract_event", extract)

    reply, status, _token = _run(dispatcher)

    assert (reply, status) == (not_understood("ru"), None)
    assert calls["calendar_create_event"] == [] and calls["schedule_event"] == []


def test_open_media_corrects_query_and_builds_search_target(
    monkeypatch: pytest.MonkeyPatch, resolution: _Resolution
) -> None:
    dispatcher, calls = _dispatcher("open_media")
    resolution.interpret = Command(name="open_media", params={"query": " бохемиан рапсоди "})

    async def correct(query: str) -> str:
        return "Bohemian Rhapsody" if query == "бохемиан рапсоди" else query

    monkeypatch.setattr(web_pipeline.media_query_correction, "correct_query", correct)
    monkeypatch.setattr(web_pipeline.media_youtube, "build_search_url", lambda query: f"yt://{query}")

    _run(dispatcher)

    assert calls["open_media"] == [{"query": " бохемиан рапсоди ", "target": "yt://Bohemian Rhapsody"}]


def test_open_media_without_query_replies_not_understood(resolution: _Resolution) -> None:
    dispatcher, calls = _dispatcher("open_media")
    resolution.interpret = Command(name="open_media", params={"query": "  "})

    reply, status, _token = _run(dispatcher)

    assert (reply, status) == (not_understood("ru"), None)
    assert calls["open_media"] == []


def test_open_app_uses_confidently_resolved_target(monkeypatch: pytest.MonkeyPatch, resolution: _Resolution) -> None:
    dispatcher, calls = _dispatcher("open_app")
    resolution.interpret = Command(name="open_app", params={"target": "телега"})

    async def resolve(query: str) -> Any:
        return SimpleNamespace(is_confident=True, app=SimpleNamespace(launch_target="telegram-desktop"))

    monkeypatch.setattr(web_pipeline.app_resolver, "resolve", resolve)

    _run(dispatcher)

    assert calls["open_app"] == [{"target": "telegram-desktop"}]


@pytest.mark.parametrize("outcome", ["unsure", "none", "error"])
def test_open_app_keeps_raw_target_when_not_confident(
    monkeypatch: pytest.MonkeyPatch, resolution: _Resolution, outcome: str
) -> None:
    dispatcher, calls = _dispatcher("open_app")
    resolution.interpret = Command(name="open_app", params={"target": "телега"})

    async def resolve(query: str) -> Any:
        if outcome == "error":
            raise OSError("catalog unreadable")
        if outcome == "none":
            return None
        return SimpleNamespace(is_confident=False, app=SimpleNamespace(launch_target="telegram-desktop"))

    monkeypatch.setattr(web_pipeline.app_resolver, "resolve", resolve)

    _reply, status, _token = _run(dispatcher)

    assert status == "executed"
    assert calls["open_app"] == [{"target": "телега"}]


def test_ui_action_is_grounded_and_requires_confirmation(
    monkeypatch: pytest.MonkeyPatch, resolution: _Resolution
) -> None:
    dispatcher, calls = _dispatcher(dangerous=("ui_action",))
    resolution.interpret = Command(name="ui_action", params={"raw_text": "нажми кнопку отправить"})
    steps = ["step-1"]

    async def ground(raw_text: str) -> list[str]:
        return steps

    monkeypatch.setattr(web_pipeline.ui_service_layer, "ground_instruction", ground)
    monkeypatch.setattr(web_pipeline.ui_service_layer, "to_command_params", lambda s: [{"action": "click"}])
    monkeypatch.setattr(web_pipeline.ui_announce, "describe_steps", lambda s, language: "Нажму «Отправить».")

    reply, status, token = _run(dispatcher)

    assert status == "confirmation_required"
    assert token
    assert calls["ui_action"] == []
    response = asyncio.run(dispatcher.confirm(token or "", approved=True))
    assert response.status.value == "executed"
    assert calls["ui_action"] == [{"steps": [{"action": "click"}], "announcement": "Нажму «Отправить»."}]


@pytest.mark.parametrize("outcome", ["empty", "error", "blank"])
def test_ui_action_without_steps_replies_not_understood(
    monkeypatch: pytest.MonkeyPatch, resolution: _Resolution, outcome: str
) -> None:
    dispatcher, _calls = _dispatcher(dangerous=("ui_action",))
    resolution.interpret = Command(name="ui_action", params={"raw_text": "" if outcome == "blank" else "нажми что-то"})

    async def ground(raw_text: str) -> list[str]:
        if outcome == "error":
            raise RuntimeError("vision model unavailable")
        return []

    monkeypatch.setattr(web_pipeline.ui_service_layer, "ground_instruction", ground)

    reply, status, token = _run(dispatcher)

    assert (reply, status, token) == (not_understood("ru"), None, None)


def test_run_task_plan_builds_steps_and_requires_confirmation(
    monkeypatch: pytest.MonkeyPatch, resolution: _Resolution
) -> None:
    dispatcher, calls = _dispatcher(dangerous=("run_task_plan",))
    resolution.interpret = Command(name="run_task_plan", params={"raw_text": "подготовь отчёт"})
    plan = SimpleNamespace(
        goal_text="подготовь отчёт", steps=[SimpleNamespace(command="open_app", params={"target": "writer"})]
    )

    async def build(raw_text: str, disp: CommandDispatcher) -> Any:
        assert disp is dispatcher
        return plan

    monkeypatch.setattr(web_pipeline.task_orchestrator_service_layer, "build_plan", build)
    monkeypatch.setattr(web_pipeline.task_orchestrator_announce, "describe_plan", lambda p, language: "План: 1 шаг.")

    _reply, status, token = _run(dispatcher)

    assert status == "confirmation_required"
    asyncio.run(dispatcher.confirm(token or "", approved=True))
    assert calls["run_task_plan"] == [
        {"steps": [{"command": "open_app", "params": {"target": "writer"}}], "announcement": "План: 1 шаг."}
    ]


@pytest.mark.parametrize("outcome", ["none", "no_steps", "error"])
def test_run_task_plan_without_plan_replies_not_understood(
    monkeypatch: pytest.MonkeyPatch, resolution: _Resolution, outcome: str
) -> None:
    dispatcher, _calls = _dispatcher(dangerous=("run_task_plan",))
    resolution.interpret = Command(name="run_task_plan", params={"raw_text": "сделай всё"})

    async def build(raw_text: str, disp: CommandDispatcher) -> Any:
        if outcome == "error":
            raise RuntimeError("planner failed")
        return None if outcome == "none" else SimpleNamespace(steps=[])

    monkeypatch.setattr(web_pipeline.task_orchestrator_service_layer, "build_plan", build)

    reply, status, token = _run(dispatcher)

    assert (reply, status, token) == (not_understood("ru"), None, None)


@pytest.mark.parametrize(
    ("name", "fragment"),
    [("start_board_game", "шахматы"), ("start_os_agent", "Режим агента")],
)
def test_voice_loop_only_commands_are_refused(resolution: _Resolution, name: str, fragment: str) -> None:
    dispatcher, calls = _dispatcher(name)
    resolution.interpret = Command(name=name, params={})

    reply, status, token = _run(dispatcher)

    assert fragment in reply
    assert status is None and token is None
    assert calls[name] == []


def test_ai_router_command_goes_through_special_handling(
    monkeypatch: pytest.MonkeyPatch, resolution: _Resolution
) -> None:
    dispatcher, calls = _dispatcher("open_media")
    resolution.free_text = (Command(name="open_media", params={"query": "lofi"}), None)

    async def correct(query: str) -> str:
        return query

    monkeypatch.setattr(web_pipeline.media_query_correction, "correct_query", correct)
    monkeypatch.setattr(web_pipeline.media_youtube, "build_search_url", lambda query: f"yt://{query}")

    _run(dispatcher)

    assert calls["open_media"] == [{"query": "lofi", "target": "yt://lofi"}]


def test_multi_command_reports_done_failed_and_deferred_parts(
    monkeypatch: pytest.MonkeyPatch, resolution: _Resolution
) -> None:
    dispatcher, calls = _dispatcher("mute", dangerous=("shutdown",))
    mapping: dict[str, Command] = {
        "выключи звук": Command(name="mute", params={}),
        "выключи компьютер": Command(name="shutdown", params={}),
    }
    monkeypatch.setattr(web_pipeline, "interpret", lambda text, language: mapping.get(text.strip()))
    monkeypatch.setattr(
        web_pipeline.multi_command_parser,
        "split_commands",
        lambda text, language: ["выключи звук", "абракадабра", "выключи компьютер"] if "," in text else [text],
    )

    reply, status, token = _run(dispatcher, "выключи звук, абракадабра, выключи компьютер")

    assert (status, token) == (None, None)
    assert reply == ("Mute ok. Не понял: «абракадабра». Требуют отдельного подтверждения: «выключи компьютер»")
    assert calls["mute"] == [{}]
    assert calls["shutdown"] == []
    assert dispatcher._pending == {}


def test_multi_command_with_nothing_resolved_replies_not_understood(
    monkeypatch: pytest.MonkeyPatch, resolution: _Resolution
) -> None:
    monkeypatch.setattr(web_pipeline.multi_command_parser, "split_commands", lambda text, language: [text])
    monkeypatch.setattr(web_pipeline, "interpret", lambda text, language: None)

    reply, status, _token = asyncio.run(
        web_pipeline._resolve_and_dispatch_multi(CommandDispatcher(), ["a", "b"], "ru", "ru")
    )

    assert reply == "Не понял: «a», «b»"
    assert status is None


def test_chained_text_that_is_itself_a_single_command_is_not_split(
    monkeypatch: pytest.MonkeyPatch, resolution: _Resolution
) -> None:
    dispatcher, calls = _dispatcher("search")
    resolution.interpret = Command(name="search", params={"q": "кошки и собаки"})
    monkeypatch.setattr(
        web_pipeline.multi_command_parser, "split_commands", lambda text, language: ["найди кошки", "собаки"]
    )

    _reply, status, _token = _run(dispatcher, "найди кошки и собаки")

    assert status == "executed"
    assert calls["search"] == [{"q": "кошки и собаки"}]


@pytest.mark.parametrize("approved", [True, False])
def test_a_guess_of_a_local_model_runs_only_after_a_yes(resolution: _Resolution, approved: bool) -> None:
    dispatcher, calls = _dispatcher("get_volume")
    resolution.free_text = (Command(name="get_volume", params={}, guessed=True), None)

    reply, status, token = _run(dispatcher)

    assert (reply, status) == ("Вы имели в виду: узнать громкость?", "confirmation_required")
    assert calls["get_volume"] == []
    assert token is not None
    asyncio.run(dispatcher.confirm(token, approved))
    assert calls["get_volume"] == ([{}] if approved else [])


def test_a_dangerous_guess_is_asked_about_once(resolution: _Resolution) -> None:
    dispatcher, calls = _dispatcher(dangerous=("delete_folder",))
    resolution.free_text = (Command(name="delete_folder", params={"path": "/tmp/x"}, guessed=True), None)

    reply, status, token = _run(dispatcher)

    assert status == "confirmation_required" and token is not None
    assert reply.startswith("Безвозвратно удалить «/tmp/x»?")
    asyncio.run(dispatcher.confirm(token, True))
    assert calls["delete_folder"] == [{"path": "/tmp/x"}]


def test_a_guess_without_its_parameter_is_not_understood(resolution: _Resolution) -> None:
    dispatcher, calls = _dispatcher("web_search")
    resolution.free_text = (Command(name="web_search", params={"query": ""}, guessed=True), None)

    assert _run(dispatcher)[:2] == (not_understood("ru"), None)
    assert calls["web_search"] == []


def test_a_command_chosen_by_a_cloud_model_runs_at_once(resolution: _Resolution) -> None:
    dispatcher, calls = _dispatcher("get_volume")
    resolution.free_text = (Command(name="get_volume", params={}), None)

    assert _run(dispatcher)[1] == "executed"
    assert calls["get_volume"] == [{}]


@pytest.mark.parametrize("approved", [True, False])
def test_a_spoilt_reminder_is_saved_only_after_a_yes(resolution: _Resolution, approved: bool) -> None:
    dispatcher, calls = _dispatcher("calendar_create_event")

    reply, status, token = _run(dispatcher, "Напомню воскресенье 12 часов полить цветы.")

    assert reply.startswith("Напомнить ") and reply.endswith(" в 12:00: «полить цветы»?")
    assert status == "confirmation_required" and token is not None
    assert calls["calendar_create_event"] == []
    asyncio.run(dispatcher.confirm(token, approved))
    assert [params["title"] for params in calls["calendar_create_event"]] == (["полить цветы"] if approved else [])


def test_a_loose_local_match_is_asked_about(resolution: _Resolution) -> None:
    dispatcher, calls = _dispatcher("change_volume")
    resolution.classifier = Command(name="change_volume", params={"delta_percent": "10"}, guessed=True)

    reply, status, _token = _run(dispatcher)

    assert (reply, status) == ("Вы имели в виду: сделать громче?", "confirmation_required")
    assert calls["change_volume"] == []
