from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

import core.voice.pipeline as pipeline_module
from core.dispatcher import CommandDispatcher
from core.voice.flows import free_text, launching, scheduling, utterance
from core.voice.intent import Command
from core.voice.pipeline import VoiceAssistantLoop
from core.voice.stt import TranscriptionResult


class _FakeSTT:
    def __init__(self, texts: list[str]) -> None:
        self._texts = iter(texts)

    def transcribe(self, audio, language=None) -> TranscriptionResult:
        return TranscriptionResult(text=next(self._texts), detected_language="ru", language_probability=0.99)


class _FakeTTS:
    def synthesize(self, text: str, language: str):
        return np.ones(1, dtype=np.float32), 16000


class _ScheduleSpy:
    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.params: list[dict] = []

    def schedule(self, uow, command, run_at, original_text, pre_confirmed=False):
        self.params.append(command.params)
        self.calls.append((command.name, pre_confirmed))
        return 1


def _loop(
    monkeypatch, dispatcher, resolved: Command | None, app: object | None = None
) -> tuple[VoiceAssistantLoop, _ScheduleSpy, list[str]]:
    loop = VoiceAssistantLoop(dispatcher)

    async def resolve_app(query: str) -> object | None:
        return app

    monkeypatch.setattr(launching.app_resolver, "resolve", resolve_app)
    spy = _ScheduleSpy()
    spoken: list[str] = []
    monkeypatch.setattr(scheduling, "delayed_service_layer", spy)
    monkeypatch.setattr(scheduling.delayed_resolver, "resolve_command", lambda remainder, lang: resolved)
    monkeypatch.setattr(
        pipeline_module.audio_io,
        "record_until_silence",
        lambda settings, stop_event, **kwargs: np.ones(1, dtype=np.float32),
    )
    monkeypatch.setattr(loop, "_learn_facts", lambda text, language: None)
    monkeypatch.setattr(loop, "_speak_safely", lambda tts, text, language: spoken.append(text) or False)
    return loop, spy, spoken


def test_delayed_command_schedules_without_dispatching(monkeypatch) -> None:
    ran: list[str] = []

    async def open_app(_params):
        ran.append("open_app")
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("open_app", open_app, dangerous=False, description="")
    loop, spy, spoken = _loop(monkeypatch, dispatcher, Command(name="open_app", params={"target": "браузер"}))

    result = loop._handle_command(_FakeSTT(["открой браузер через 10 минут"]), _FakeTTS())

    assert ran == []
    assert [c[0] for c in spy.calls] == ["open_app"]
    assert spy.calls[0][1] is False
    assert any("через 10 мин" in text for text in spoken)
    assert result is False


def test_unresolved_delayed_command_is_spoken_back(monkeypatch) -> None:
    dispatcher = CommandDispatcher()
    loop, spy, spoken = _loop(monkeypatch, dispatcher, None)

    loop._handle_command(_FakeSTT(["поболтай через 10 минут"]), _FakeTTS())

    assert spy.calls == []
    assert any("не понял" in text.lower() for text in spoken)


def test_dangerous_delayed_command_is_confirmed_then_scheduled_preconfirmed(monkeypatch) -> None:
    dispatcher = CommandDispatcher()

    async def shutdown(_params):
        return {}

    dispatcher.register("shutdown", shutdown, dangerous=True, description="")
    loop, spy, spoken = _loop(monkeypatch, dispatcher, Command(name="shutdown", params={}))
    result = loop._handle_command(_FakeSTT(["выключи компьютер через час", "да"]), _FakeTTS())

    assert [c[0] for c in spy.calls] == ["shutdown"]
    assert spy.calls[0][1] is True
    assert result is False


def test_dangerous_delayed_command_declined_is_not_scheduled(monkeypatch) -> None:
    dispatcher = CommandDispatcher()

    async def shutdown(_params):
        return {}

    dispatcher.register("shutdown", shutdown, dangerous=True, description="")
    loop, spy, spoken = _loop(monkeypatch, dispatcher, Command(name="shutdown", params={}))

    loop._handle_command(_FakeSTT(["выключи компьютер через час", "нет не надо"]), _FakeTTS())

    assert spy.calls == []
    assert any("не откладываю" in text.lower() for text in spoken)


def _shutdown_dispatcher(ran: list[str]) -> CommandDispatcher:
    async def shutdown(_params):
        ran.append("shutdown")
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("shutdown", shutdown, dangerous=True, description="")
    return dispatcher


def test_unreadable_delay_is_refused_and_never_runs_now(monkeypatch) -> None:
    ran: list[str] = []
    dispatcher = _shutdown_dispatcher(ran)
    loop, spy, spoken = _loop(monkeypatch, dispatcher, Command(name="shutdown", params={}))

    result = loop._handle_command(_FakeSTT(["выключи компьютер через несколько часов", "да"]), _FakeTTS())

    assert ran == []
    assert spy.calls == []
    assert any("когда выполнить" in text and "через несколько часов" in text for text in spoken)
    assert result is False


def test_delay_said_in_words_is_scheduled_not_run(monkeypatch) -> None:
    ran: list[str] = []
    dispatcher = _shutdown_dispatcher(ran)
    loop, spy, spoken = _loop(monkeypatch, dispatcher, Command(name="shutdown", params={}))

    loop._handle_command(_FakeSTT(["выключи компьютер через два часа", "да"]), _FakeTTS())

    assert ran == []
    assert [c[0] for c in spy.calls] == ["shutdown"]
    assert any("через 2 ч" in text for text in spoken)


def test_delayed_reminder_is_saved_in_the_calendar(monkeypatch) -> None:
    created: list[dict] = []

    async def calendar_create_event(params):
        created.append(params)
        return {"message": f"Событие «{params['title']}» добавлено."}

    dispatcher = CommandDispatcher()
    dispatcher.register("calendar_create_event", calendar_create_event, dangerous=False, description="")
    loop, spy, spoken = _loop(monkeypatch, dispatcher, None)

    loop._handle_command(_FakeSTT(["напомни через 10 минут позвонить маме"]), _FakeTTS())

    assert spy.calls == []
    assert [params["title"] for params in created] == ["позвонить маме"]
    assert any("позвонить маме" in text for text in spoken)


def test_delayed_command_unknown_to_the_dispatcher_is_answered(monkeypatch) -> None:
    loop, spy, spoken = _loop(monkeypatch, CommandDispatcher(), Command(name="mystery", params={}))

    loop._handle_command(_FakeSTT(["сделай загадку через 10 минут"]), _FakeTTS())

    assert spy.calls == []
    assert any("такой команды нет" in text for text in spoken)


def test_delayed_media_without_a_query_is_answered_not_queued(monkeypatch) -> None:
    dispatcher = CommandDispatcher()

    async def open_media(_params):
        return {}

    dispatcher.register("open_media", open_media, dangerous=False, description="")
    loop, spy, spoken = _loop(
        monkeypatch, dispatcher, Command(name="open_media", params={"kind": "music", "query": ""})
    )

    loop._handle_command(_FakeSTT(["включи музыку через 10 минут"]), _FakeTTS())

    assert spy.calls == []
    assert any("что именно включить" in text for text in spoken)


def test_delayed_open_app_is_queued_with_the_installed_app(monkeypatch) -> None:
    async def open_app(_params):
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("open_app", open_app, dangerous=False, description="")
    app = SimpleNamespace(
        is_confident=True, app=SimpleNamespace(launch_target="gnome-calculator", display_name="Calculator")
    )
    command = Command(name="open_app", params={"target": "калькулятор"})
    loop, spy, _spoken = _loop(monkeypatch, dispatcher, command, app)

    loop._handle_command(_FakeSTT(["открой калькулятор через 1 минуту"]), _FakeTTS())

    assert spy.params == [{"target": "gnome-calculator"}]


@pytest.mark.parametrize(("answer", "saved"), [("да", ["полить цветы"]), ("нет", [])])
def test_a_spoilt_reminder_is_asked_about_by_voice(monkeypatch, answer: str, saved: list[str]) -> None:
    created: list[str] = []

    async def calendar_create_event(params):
        created.append(params["title"])
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("calendar_create_event", calendar_create_event, dangerous=False, description="")
    loop, _spy, spoken = _loop(monkeypatch, dispatcher, None)

    loop._handle_command(_FakeSTT(["Напомню воскресенье 12 часов полить цветы.", answer]), _FakeTTS())

    assert any(text.startswith("Напомнить ") for text in spoken)
    assert created == saved


@pytest.mark.parametrize(("answer", "runs"), [("да", 1), ("нет", 0)])
def test_a_guess_of_a_local_model_is_asked_about_by_voice(monkeypatch, answer: str, runs: int) -> None:
    ran: list[dict] = []

    async def get_volume(params):
        ran.append(params)
        return {}

    async def resolve_free_text(text, commands, **kwargs):
        return Command(name="get_volume", params={}, guessed=True), None

    dispatcher = CommandDispatcher()
    dispatcher.register("get_volume", get_volume, dangerous=False, description="")
    loop, _spy, spoken = _loop(monkeypatch, dispatcher, None)
    monkeypatch.setattr(free_text.ai_router, "resolve_free_text", resolve_free_text)
    monkeypatch.setattr(utterance.command_classifier, "match_system_command", lambda text: None)

    loop._handle_command(_FakeSTT(["что там по звуку", answer]), _FakeTTS())

    assert "Вы имели в виду: узнать громкость?" in spoken
    assert len(ran) == runs


@pytest.mark.parametrize(("answer", "runs"), [("да", 1), ("нет", 0)])
def test_a_loose_local_match_is_asked_about_by_voice(monkeypatch, answer: str, runs: int) -> None:
    ran: list[dict] = []

    async def change_volume(params):
        ran.append(params)
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("change_volume", change_volume, dangerous=False, description="")
    loop, _spy, spoken = _loop(monkeypatch, dispatcher, None)
    guess = Command(name="change_volume", params={"delta_percent": "10"}, guessed=True)
    monkeypatch.setattr(utterance.command_classifier, "match_system_command", lambda text: guess)

    loop._handle_command(_FakeSTT(["расскажи коротко", answer]), _FakeTTS())

    assert "Вы имели в виду: сделать громче?" in spoken
    assert len(ran) == runs
