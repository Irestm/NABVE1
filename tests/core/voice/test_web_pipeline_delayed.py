from __future__ import annotations

import asyncio
from types import SimpleNamespace

import core.voice.web_pipeline as web_pipeline
from core.dispatcher import CommandDispatcher, build_dispatcher
from core.voice.intent import Command


class _ScheduleSpy:
    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.params: list[dict] = []

    def schedule(self, uow, command, run_at, original_text, pre_confirmed=False):
        self.params.append(command.params)
        self.calls.append((command.name, run_at, original_text, pre_confirmed))
        return 1


def _patch(monkeypatch, resolved: Command | None, app: object | None = None) -> _ScheduleSpy:
    spy = _ScheduleSpy()

    async def resolve_app(query: str) -> object | None:
        return app

    monkeypatch.setattr(web_pipeline.app_resolver, "resolve", resolve_app)
    monkeypatch.setattr(web_pipeline, "delayed_service_layer", spy)
    monkeypatch.setattr(web_pipeline.delayed_resolver, "resolve_command", lambda remainder, lang: resolved)
    return spy


def test_delayed_command_is_scheduled_not_dispatched(monkeypatch) -> None:
    dispatched: list[str] = []

    async def open_app(_params):
        dispatched.append("open_app")
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("open_app", open_app, dangerous=False, description="")
    spy = _patch(monkeypatch, Command(name="open_app", params={"target": "браузер"}))

    reply, status, token = asyncio.run(
        web_pipeline._resolve_and_dispatch(dispatcher, "открой браузер через 10 минут", "ru", "ru")
    )

    assert dispatched == []
    assert len(spy.calls) == 1
    assert spy.calls[0][0] == "open_app"
    assert "через 10 мин" in reply
    assert status is None and token is None


def test_delayed_command_that_cannot_be_resolved_is_reported(monkeypatch) -> None:
    dispatcher = CommandDispatcher()
    spy = _patch(monkeypatch, None)

    reply, status, token = asyncio.run(
        web_pipeline._resolve_and_dispatch(dispatcher, "побеседуй о жизни через 10 минут", "ru", "ru")
    )

    assert spy.calls == []
    assert "не понял" in reply.lower()


def test_dangerous_delayed_command_is_refused_on_the_stateless_endpoint(monkeypatch) -> None:
    dispatcher = build_dispatcher()
    spy = _patch(monkeypatch, Command(name="shutdown", params={}))

    reply, status, token = asyncio.run(
        web_pipeline._resolve_and_dispatch(dispatcher, "выключи компьютер через час", "ru", "ru")
    )

    assert spy.calls == []
    assert "подтверждени" in reply.lower()


def test_unreadable_delay_is_refused_on_the_web_endpoint(monkeypatch) -> None:
    dispatched: list[str] = []

    async def open_app(_params):
        dispatched.append("open_app")
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("open_app", open_app, dangerous=False, description="")
    spy = _patch(monkeypatch, Command(name="open_app", params={"target": "браузер"}))

    reply, status, token = asyncio.run(
        web_pipeline._resolve_and_dispatch(dispatcher, "open the browser in a few minutes", "en", "en")
    )

    assert dispatched == []
    assert spy.calls == []
    assert "in a few minutes" in reply and "when" in reply


def test_delayed_reminder_goes_to_the_calendar_on_the_web_endpoint(monkeypatch) -> None:
    created: list[dict] = []

    async def calendar_create_event(params):
        created.append(params)
        return {"message": "ok"}

    dispatcher = CommandDispatcher()
    dispatcher.register("calendar_create_event", calendar_create_event, dangerous=False, description="")
    spy = _patch(monkeypatch, None)

    reply, status, token = asyncio.run(
        web_pipeline._resolve_and_dispatch(dispatcher, "нагадай через пів години подзвонити мамі", "uk", "uk")
    )

    assert spy.calls == []
    assert [params["title"] for params in created] == ["подзвонити мамі"]
    assert reply == "ok"


def test_delayed_media_without_a_query_is_answered_on_the_web_endpoint(monkeypatch) -> None:
    dispatcher = CommandDispatcher()

    async def open_media(_params):
        return {}

    dispatcher.register("open_media", open_media, dangerous=False, description="")
    spy = _patch(monkeypatch, Command(name="open_media", params={"kind": "music", "query": ""}))

    reply, status, token = asyncio.run(
        web_pipeline._resolve_and_dispatch(dispatcher, "увімкни музику о 23:00", "uk", "uk")
    )

    assert spy.calls == []
    assert "що саме увімкнути" in reply.lower()


def test_delayed_open_app_is_queued_with_the_installed_app(monkeypatch) -> None:
    dispatcher = build_dispatcher(60)
    app = SimpleNamespace(is_confident=True, app=SimpleNamespace(launch_target="gnome-calculator"))
    spy = _patch(monkeypatch, Command(name="open_app", params={"target": "калькулятор"}), app)

    asyncio.run(web_pipeline._resolve_and_dispatch(dispatcher, "открой калькулятор через 1 минуту", "ru", "ru"))

    assert spy.params == [{"target": "gnome-calculator"}]
