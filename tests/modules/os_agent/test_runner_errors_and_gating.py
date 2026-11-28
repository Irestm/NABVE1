from __future__ import annotations

import asyncio
from typing import Any

import pytest

from modules.os_agent import runner
from modules.os_agent.domain import AgentDecision
from modules.os_agent.safety import is_write_action
from modules.ui_automation.domain import UIElement, UIStep


class _ActiveWindow:
    def __init__(self, title: str = "Окно") -> None:
        self.title = title


class _FakeOsAdapter:
    def __init__(self, active: _ActiveWindow | None = None, fail_on: str | None = None) -> None:
        self._active = active if active is not None else _ActiveWindow()
        self._fail_on = fail_on
        self.actions: list[tuple[str, tuple[Any, ...]]] = []

    def get_active_window(self) -> _ActiveWindow | None:
        if self._fail_on == "get_active_window":
            raise RuntimeError("xdotool missing")
        return self._active

    def _record(self, name: str, *args: Any) -> None:
        if self._fail_on == name:
            raise RuntimeError(f"{name} failed")
        self.actions.append((name, args))

    def click(self, x: int, y: int, button: str = "left") -> None:
        self._record("click", x, y, button)

    def type_text(self, text: str) -> None:
        self._record("type_text", text)

    def press_key(self, key: str) -> None:
        self._record("press_key", key)


def _element(role: str = "page tab", name: str = "Настройки") -> UIElement:
    return UIElement(index=0, role=role, name=name, bbox=(100, 200, 40, 20))


def _install(
    monkeypatch: pytest.MonkeyPatch,
    adapter: _FakeOsAdapter,
    decisions: list[AgentDecision | None],
    elements_error: Exception | None = None,
) -> list[list[str]]:
    seen_journals: list[list[str]] = []
    monkeypatch.setattr(runner, "get_os_adapter", lambda: adapter)

    async def _elements(_active: Any) -> list[UIElement]:
        if elements_error is not None:
            raise elements_error
        return [_element()]

    monkeypatch.setattr(runner.ui_service_layer, "list_active_elements", _elements)
    calls = {"n": 0}

    async def _decide(task: str, title: str, elements: list[UIElement], journal: list[str]) -> AgentDecision | None:
        seen_journals.append(list(journal))
        index = min(calls["n"], len(decisions) - 1)
        calls["n"] += 1
        return decisions[index]

    monkeypatch.setattr(runner.planner, "decide_next", _decide)
    monkeypatch.setattr(runner.planner, "has_available_adapter", lambda: True)
    return seen_journals


def test_get_active_window_exception_is_stuck_without_actions(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _FakeOsAdapter(fail_on="get_active_window")
    _install(monkeypatch, adapter, [AgentDecision(kind="done")])

    session = asyncio.run(runner.run_task("задача"))

    assert session.outcome == "stuck"
    assert session.summary == "не удалось определить активное окно."
    assert adapter.actions == []


def test_listing_elements_exception_is_stuck(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _FakeOsAdapter()
    _install(monkeypatch, adapter, [AgentDecision(kind="done")], elements_error=RuntimeError("AT-SPI down"))

    session = asyncio.run(runner.run_task("задача"))

    assert session.outcome == "stuck"
    assert session.summary == "не удалось прочитать интерфейс активного окна."


def test_failing_free_step_stops_loop_and_is_not_journaled(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _FakeOsAdapter(fail_on="click")
    step = UIStep(action="click", element=_element())
    _install(monkeypatch, adapter, [AgentDecision(kind="step", step=step), AgentDecision(kind="done")])

    session = asyncio.run(runner.run_task("открой вкладку"))

    assert session.outcome == "stuck"
    assert session.summary == "не получилось выполнить действие на экране."
    assert session.journal == []
    assert session.pending == []


def test_failing_free_key_press_stops_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _FakeOsAdapter(fail_on="press_key")
    step = UIStep(action="press_key", key="tab")
    _install(monkeypatch, adapter, [AgentDecision(kind="step", step=step), AgentDecision(kind="done")])

    session = asyncio.run(runner.run_task("перейди дальше"))

    assert session.outcome == "stuck"


def test_free_navigation_key_executes_and_is_journaled(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _FakeOsAdapter()
    step = UIStep(action="press_key", key="Tab")
    journals = _install(monkeypatch, adapter, [AgentDecision(kind="step", step=step), AgentDecision(kind="done")])

    session = asyncio.run(runner.run_task("перейди дальше"))

    assert adapter.actions == [("press_key", ("Tab",))]
    assert session.outcome == "done"
    assert journals[0] == []
    assert journals[1][0].startswith("Выполнено: ")


def test_enter_key_is_queued_never_pressed(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _FakeOsAdapter()
    step = UIStep(action="press_key", key="Return")
    _install(monkeypatch, adapter, [AgentDecision(kind="step", step=step, reason="отправить форму"), AgentDecision(kind="done")])

    session = asyncio.run(runner.run_task("отправь форму"))

    assert adapter.actions == []
    assert session.pending == [step]
    assert session.journal[0].endswith(" (отправить форму)")
    assert session.journal[0].startswith("Запланировано: ")


def test_destructive_link_click_is_queued(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _FakeOsAdapter()
    step = UIStep(action="click", element=_element(role="link", name="Удалить аккаунт"))
    _install(monkeypatch, adapter, [AgentDecision(kind="step", step=step), AgentDecision(kind="done")])

    session = asyncio.run(runner.run_task("удали аккаунт"))

    assert adapter.actions == []
    assert session.pending == [step]


def test_done_without_reason_uses_default_summary(monkeypatch: pytest.MonkeyPatch) -> None:
    _install(monkeypatch, _FakeOsAdapter(), [AgentDecision(kind="done")])

    session = asyncio.run(runner.run_task("задача"))

    assert session.summary == "Готово."


def test_stuck_without_reason_uses_default_summary(monkeypatch: pytest.MonkeyPatch) -> None:
    _install(monkeypatch, _FakeOsAdapter(), [AgentDecision(kind="stuck")])

    session = asyncio.run(runner.run_task("задача"))

    assert session.outcome == "stuck"
    assert session.summary == "не смог продолжить."


def test_planner_none_with_adapter_available_sets_stuck_summary(monkeypatch: pytest.MonkeyPatch) -> None:
    _install(monkeypatch, _FakeOsAdapter(), [None])

    session = asyncio.run(runner.run_task("задача"))

    assert session.outcome == "stuck"
    assert session.summary == "не смог понять, что делать дальше."


def test_queued_steps_survive_later_stuck(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _FakeOsAdapter()
    write = UIStep(action="type_text", text="секрет")
    _install(
        monkeypatch,
        adapter,
        [AgentDecision(kind="step", step=write), AgentDecision(kind="stuck", reason="не вижу кнопку")],
    )

    session = asyncio.run(runner.run_task("введи пароль"))

    assert session.outcome == "stuck"
    assert session.pending == [write]
    assert adapter.actions == []


def test_click_uses_element_center(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _FakeOsAdapter()
    step = UIStep(action="click", element=_element())
    _install(monkeypatch, adapter, [AgentDecision(kind="step", step=step), AgentDecision(kind="done")])

    asyncio.run(runner.run_task("открой вкладку"))

    assert adapter.actions == [("click", (120, 210, "left"))]


@pytest.mark.parametrize("key", ["shift+tab", "Page_Down", "pagedown", "  esc  ", "HOME", "end", "up"])
def test_navigation_keys_are_free(key: str) -> None:
    assert is_write_action(UIStep(action="press_key", key=key)) is False


@pytest.mark.parametrize("key", ["enter", "space", "ctrl+s", "delete", "alt+f4", "", None])
def test_other_or_missing_keys_are_write(key: str | None) -> None:
    assert is_write_action(UIStep(action="press_key", key=key)) is True


@pytest.mark.parametrize(
    "name",
    ["Отправить", "Надіслати", "Підтвердити", "Оплатить", "Купить сейчас", "SUBMIT", "Send", "Pay now", "Checkout", "Удалить"],
)
def test_commit_keywords_force_write_on_nav_roles(name: str) -> None:
    assert is_write_action(UIStep(action="click", element=_element(role="link", name=name))) is True


@pytest.mark.parametrize("name", ["Deleted items", "Sender info", "Настройки", "Inbox", ""])
def test_nav_role_with_neutral_name_is_free(name: str) -> None:
    assert is_write_action(UIStep(action="click", element=_element(role="menu item", name=name))) is False


@pytest.mark.parametrize("role", ["push button", "text", "check box", "toggle button", "", "Link"])
def test_unknown_or_non_nav_roles_are_write(role: str) -> None:
    assert is_write_action(UIStep(action="click", element=_element(role=role, name="Настройки"))) is True


@pytest.mark.xfail(
    reason=(
        "BUG: _COMMIT_KEYWORDS (modules/os_agent/safety.py:28-32) заявлен как ru/uk/en, но не покрывает "
        "украинские «Видалити»/«Зберегти» — ссылка/пункт меню с таким именем исполняется без подтверждения"
    ),
    strict=True,
)
@pytest.mark.parametrize("name", ["Видалити акаунт", "Зберегти"])
def test_ukrainian_delete_and_save_force_write(name: str) -> None:
    assert is_write_action(UIStep(action="click", element=_element(role="link", name=name))) is True
