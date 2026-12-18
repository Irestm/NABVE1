from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from core.dispatcher import CommandDispatcher
from core.i18n import language_scope
from core.models import CommandResponse, CommandStatus
from core.voice.responses import localize_response
from modules.task_orchestrator import handlers
from modules.task_orchestrator.confirmation import request_plan


def _dispatcher() -> tuple[CommandDispatcher, list[str]]:
    dispatcher = CommandDispatcher()
    calls: list[str] = []

    def add(name: str, dangerous: bool, fails: bool = False) -> None:
        async def handler(params: dict[str, Any]) -> dict[str, Any]:
            calls.append(name)
            if fails:
                raise ValueError("Не вышло.")
            return {"message": f"{name} готово."}

        dispatcher.register(name, handler, dangerous=dangerous)

    add("open_app", False)
    add("list_windows", False)
    add("delete_folder", True)
    add("shutdown", True)
    add("password_delete", True, fails=True)
    handlers.register_commands(dispatcher)
    return dispatcher, calls


def _request(dispatcher: CommandDispatcher, *commands: str, language: str = "ru") -> CommandResponse:
    steps = [{"command": name, "params": {"path": "/tmp/old"} if name == "delete_folder" else {}} for name in commands]
    return request_plan(dispatcher, steps, "порядок", "Выполняю план.", language)


async def _answer(dispatcher: CommandDispatcher, response: CommandResponse, approved: bool) -> CommandResponse:
    assert response.status is CommandStatus.CONFIRMATION_REQUIRED and response.token
    return await dispatcher.confirm(response.token, approved)


async def test_every_dangerous_step_is_asked_about_and_the_plan_goes_on() -> None:
    dispatcher, calls = _dispatcher()
    plan = _request(dispatcher, "open_app", "delete_folder", "list_windows", "shutdown")
    assert plan.message == (
        "Выполнить план «порядок»? Шаги: open app → удалить «/tmp/old» → показать список окон → выключить компьютер."
    )
    assert calls == []

    first = await _answer(dispatcher, plan, True)
    assert first.message == "Безвозвратно удалить «/tmp/old»? Скажите «да» или «нет»."
    assert calls == ["open_app"]

    second = await _answer(dispatcher, first, True)
    assert second.message == "Выключить компьютер? Скажите «да» или «нет»."
    assert calls == ["open_app", "delete_folder", "list_windows"]

    last = await _answer(dispatcher, second, True)
    assert last.status is CommandStatus.EXECUTED
    assert calls[-1] == "shutdown"


async def test_refusal_drops_the_step_and_the_rest() -> None:
    dispatcher, calls = _dispatcher()
    step = await _answer(dispatcher, _request(dispatcher, "delete_folder", "list_windows"), True)

    declined = await _answer(dispatcher, step, False)

    assert declined.status is CommandStatus.CANCELLED
    assert declined.message == "Хорошо, этот шаг и остаток плана не выполняю."
    assert calls == []
    assert step.token is not None
    assert (await dispatcher.confirm(step.token, True)).status is CommandStatus.FAILED


async def test_failed_dangerous_step_stops_the_plan() -> None:
    dispatcher, calls = _dispatcher()
    step = await _answer(dispatcher, _request(dispatcher, "password_delete", "list_windows"), True)

    assert (await _answer(dispatcher, step, True)).status is CommandStatus.FAILED
    assert calls == ["password_delete"]


async def test_questions_keep_the_language_of_the_conversation() -> None:
    dispatcher, _ = _dispatcher()
    step = await _answer(dispatcher, _request(dispatcher, "delete_folder", language="en"), True)

    assert step.message == "Permanently delete “/tmp/old”? Say yes or no."


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("ru", "Безвозвратно удалить «{path}»? Скажите «да» или «нет»."),
        ("uk", "Безповоротно видалити «{path}»? Скажіть «так» або «ні»."),
    ],
)
async def test_single_deletion_names_the_full_path(language: str, expected: str) -> None:
    dispatcher, _ = _dispatcher()
    with language_scope(language):
        response = await dispatcher.dispatch("delete_folder", {"path": "~/old"})
        assert localize_response(response, language) == expected.format(path=Path.home() / "old")
