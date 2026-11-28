from __future__ import annotations

from typing import Any

import pytest

from core.dispatcher import CommandDispatcher
from core.models import CommandStatus
from modules.wordpress_bridge import handlers, service_layer


@pytest.fixture
def recorded(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, tuple[Any, ...]]]:
    calls: list[tuple[str, tuple[Any, ...]]] = []

    def _generate(description: str, snippet: str | None = None) -> dict[str, object]:
        calls.append(("generate", (description, snippet)))
        return {"filename": "2026-01-01_fix.php", "code": "<?php"}

    def _list() -> list[dict[str, object]]:
        calls.append(("list", ()))
        return [{"filename": "a.php"}]

    def _get(filename: str) -> str:
        calls.append(("get", (filename,)))
        return "<?php echo 1;"

    def _review(filename: str) -> None:
        calls.append(("review", (filename,)))

    def _discard(filename: str) -> None:
        calls.append(("discard", (filename,)))

    monkeypatch.setattr(service_layer, "generate_php_fix", _generate)
    monkeypatch.setattr(service_layer, "list_php_fixes", _list)
    monkeypatch.setattr(service_layer, "get_php_fix_code", _get)
    monkeypatch.setattr(service_layer, "mark_php_fix_reviewed", _review)
    monkeypatch.setattr(service_layer, "discard_php_fix", _discard)
    return calls


def test_register_commands_registers_all_as_safe() -> None:
    dispatcher = CommandDispatcher()
    handlers.register_commands(dispatcher)

    names = {
        "wordpress_generate_fix",
        "wordpress_list_fixes",
        "wordpress_get_fix_code",
        "wordpress_review_fix",
        "wordpress_discard_fix",
    }
    for name in names:
        assert dispatcher.is_registered(name)
        assert dispatcher.is_dangerous(name) is False
    descriptors = {descriptor.name: descriptor.description for descriptor in dispatcher.list_commands()}
    assert "никогда не применяется на живой сайт" in descriptors["wordpress_generate_fix"].lower()


async def test_generate_fix_passes_description_and_snippet(recorded: list[tuple[str, tuple[Any, ...]]]) -> None:
    result = await handlers._handle_generate_fix({"problem_description": 500, "context_snippet": "<?php"})

    assert result == {"filename": "2026-01-01_fix.php", "code": "<?php"}
    assert recorded == [("generate", ("500", "<?php"))]


async def test_generate_fix_snippet_is_optional(recorded: list[tuple[str, tuple[Any, ...]]]) -> None:
    await handlers._handle_generate_fix({"problem_description": "белый экран"})

    assert recorded == [("generate", ("белый экран", None))]


@pytest.mark.parametrize("params", [{}, {"problem_description": ""}, {"problem_description": None}])
async def test_generate_fix_requires_description(
    params: dict[str, Any], recorded: list[tuple[str, tuple[Any, ...]]]
) -> None:
    with pytest.raises(ValueError, match="описание проблемы"):
        await handlers._handle_generate_fix(params)
    assert recorded == []


async def test_list_fixes_wraps_result(recorded: list[tuple[str, tuple[Any, ...]]]) -> None:
    assert await handlers._handle_list_fixes({}) == {"fixes": [{"filename": "a.php"}]}


async def test_get_fix_code_returns_filename_and_code(recorded: list[tuple[str, tuple[Any, ...]]]) -> None:
    result = await handlers._handle_get_fix_code({"filename": "a.php"})

    assert result == {"filename": "a.php", "code": "<?php echo 1;"}
    assert recorded == [("get", ("a.php",))]


async def test_review_and_discard_delegate(recorded: list[tuple[str, tuple[Any, ...]]]) -> None:
    assert await handlers._handle_review_fix({"filename": "a.php"}) == {"filename": "a.php"}
    assert await handlers._handle_discard_fix({"filename": "b.php"}) == {"filename": "b.php"}

    assert recorded == [("review", ("a.php",)), ("discard", ("b.php",))]


@pytest.mark.parametrize(
    "handler_name",
    ["_handle_get_fix_code", "_handle_review_fix", "_handle_discard_fix"],
)
@pytest.mark.parametrize("params", [{}, {"filename": ""}])
async def test_filename_handlers_require_filename(
    handler_name: str, params: dict[str, Any], recorded: list[tuple[str, tuple[Any, ...]]]
) -> None:
    with pytest.raises(ValueError, match="имя файла"):
        await getattr(handlers, handler_name)(params)
    assert recorded == []


async def test_dispatcher_executes_registered_command(recorded: list[tuple[str, tuple[Any, ...]]]) -> None:
    dispatcher = CommandDispatcher()
    handlers.register_commands(dispatcher)

    response = await dispatcher.dispatch("wordpress_list_fixes", {})

    assert recorded == [("list", ())]
    assert response.status == CommandStatus.EXECUTED
    assert response.result == {"fixes": [{"filename": "a.php"}]}


async def test_dispatcher_surfaces_validation_error_as_failed(recorded: list[tuple[str, tuple[Any, ...]]]) -> None:
    dispatcher = CommandDispatcher()
    handlers.register_commands(dispatcher)

    response = await dispatcher.dispatch("wordpress_review_fix", {})

    assert response.status == CommandStatus.FAILED
    assert response.message == "Не указано имя файла."
