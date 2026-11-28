from __future__ import annotations

from typing import Any

import pytest

from modules.gmail import command_parser
from modules.gmail.command_parser import ParsedGmailCommand


_SINGULAR_BUG = pytest.mark.xfail(
    reason=(
        "BUG: modules/gmail/command_parser.py:59,63,67 — шаблон 'письма?' матчит только 'письм'/'письма', "
        "а единственное число 'найди письмо от/о ...' не распознаётся правилом и уходит в AI-фолбэк"
    ),
    strict=True,
)


class _FakeAdapter:
    def __init__(self, name: str, reply: str | Exception) -> None:
        self.name = name
        self._reply = reply
        self.prompts: list[tuple[str, bool]] = []

    async def send_prompt(self, prompt: str, fast_mode: bool = False) -> str:
        self.prompts.append((prompt, fast_mode))
        if isinstance(self._reply, Exception):
            raise self._reply
        return self._reply


def _install_chain(monkeypatch: pytest.MonkeyPatch, adapters: list[_FakeAdapter]) -> list[str]:
    seen: list[str] = []

    def _chain(text: str) -> list[_FakeAdapter]:
        seen.append(text)
        return adapters

    monkeypatch.setattr(command_parser, "candidate_chain", _chain)
    return seen


@pytest.mark.parametrize(
    ("text", "action", "params"),
    [
        ("Покажи непрочитанные письма.", "list_recent_emails", {"unread_only": True}),
        ("какие непрочитанные   письма!", "list_recent_emails", {"unread_only": True}),
        ("покажи последние письма", "list_recent_emails", {}),
        ("какие последние 12 письма", "list_recent_emails", {"count": 12}),
        ("есть новые письма", "list_recent_emails", {}),
        ("что нового в почте", "list_recent_emails", {}),
        ("найди письма от Ивана Петрова", "search_emails", {"query": "from:ивана петрова"}),
        pytest.param(
            "найди письмо от Ивана", "search_emails", {"query": "from:ивана"}, marks=_SINGULAR_BUG
        ),
        ("найди письма с темой счёт", "search_emails", {"query": "счёт"}),
        ("найди письма про отпуск", "search_emails", {"query": "отпуск"}),
        ("найди письма о встрече", "search_emails", {"query": "встрече"}),
        pytest.param("найди письмо о встрече", "search_emails", {"query": "встрече"}, marks=_SINGULAR_BUG),
        pytest.param("найди письмо счёт", "search_emails", {"query": "счёт"}, marks=_SINGULAR_BUG),
        ("найди письма is:starred", "search_emails", {"query": "is:starred"}),
        ("прочитай последнее письмо от мамы", "read_email", {"sender": "мамы"}),
        ("прочитай письмо от банка", "read_email", {"sender": "банка"}),
        ("прочитай письмо с темой оплата", "read_email", {"subject_contains": "оплата"}),
        ("прочитай письмо про доставку", "read_email", {"subject_contains": "доставку"}),
        ("прочитай почту", "read_email", {}),
        ("прочитай письмо", "read_email", {}),
    ],
)
async def test_russian_patterns_never_call_ai(
    monkeypatch: pytest.MonkeyPatch, text: str, action: str, params: dict[str, Any]
) -> None:
    seen = _install_chain(monkeypatch, [])

    assert await command_parser.parse_command(text) == ParsedGmailCommand(action=action, params=params)
    assert seen == []


@pytest.mark.xfail(
    reason=(
        "BUG: modules/gmail/command_parser.py:41 — rstrip('.!') не снимает '?', поэтому вопрос "
        "'какие непрочитанные письма?' не ловится правилом и уходит в сетевой AI-фолбэк"
    ),
    strict=True,
)
async def test_question_mark_is_handled_by_patterns(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _install_chain(monkeypatch, [])

    parsed = await command_parser.parse_command("Какие непрочитанные письма?")

    assert parsed == ParsedGmailCommand(action="list_recent_emails", params={"unread_only": True})
    assert seen == []


@pytest.mark.parametrize(
    ("text", "reply", "expected"),
    [
        (
            "покажи непрочитані листи",
            '{"action": "list_recent_emails", "params": {"unread_only": true}}',
            ParsedGmailCommand(action="list_recent_emails", params={"unread_only": True}),
        ),
        (
            "знайди листи від Олени",
            'Ось: {"action": "search_emails", "params": {"query": "from:олена"}} готово',
            ParsedGmailCommand(action="search_emails", params={"query": "from:олена"}),
        ),
        (
            "прочитай останній лист",
            '{"action": "read_email", "params": {}}',
            ParsedGmailCommand(action="read_email", params={}),
        ),
        (
            "show my unread emails",
            '```json\n{"action": "list_recent_emails", "params": {"unread_only": true, "count": 3}}\n```',
            ParsedGmailCommand(action="list_recent_emails", params={"unread_only": True, "count": 3}),
        ),
        (
            "find emails from John",
            '{"action": "search_emails", "params": {"query": "from:john"}}',
            ParsedGmailCommand(action="search_emails", params={"query": "from:john"}),
        ),
        (
            "read the latest email",
            '{"action": "read_email", "params": null}',
            ParsedGmailCommand(action="read_email", params={}),
        ),
    ],
)
async def test_ukrainian_and_english_go_through_ai(
    monkeypatch: pytest.MonkeyPatch, text: str, reply: str, expected: ParsedGmailCommand
) -> None:
    adapter = _FakeAdapter("fake", reply)
    seen = _install_chain(monkeypatch, [adapter])

    assert await command_parser.parse_command(text) == expected
    assert seen == [text]
    prompt, fast_mode = adapter.prompts[0]
    assert fast_mode is True
    assert f"'{text}'" in prompt
    for action in sorted(command_parser.KNOWN_ACTIONS):
        assert action in prompt


@pytest.mark.parametrize(
    "reply",
    [
        "no json here",
        "{not valid json}",
        '{"action": "send_email", "params": {"to": "x"}}',
        '{"action": "delete_email", "params": {}}',
        '{"action": null, "params": {}}',
    ],
)
async def test_unusable_ai_replies_return_none(monkeypatch: pytest.MonkeyPatch, reply: str) -> None:
    _install_chain(monkeypatch, [_FakeAdapter("fake", reply)])

    assert await command_parser.parse_command("send an email to boss") is None


async def test_failing_adapter_falls_back_to_next(monkeypatch: pytest.MonkeyPatch) -> None:
    broken = _FakeAdapter("broken", RuntimeError("quota"))
    garbage = _FakeAdapter("garbage", "nope")
    good = _FakeAdapter("good", '{"action": "read_email", "params": {"sender": "bank"}}')
    unused = _FakeAdapter("unused", '{"action": "read_email", "params": {}}')
    _install_chain(monkeypatch, [broken, garbage, good, unused])

    parsed = await command_parser.parse_command("read the email from the bank")

    assert parsed == ParsedGmailCommand(action="read_email", params={"sender": "bank"})
    assert len(broken.prompts) == 1
    assert len(garbage.prompts) == 1
    assert unused.prompts == []


async def test_empty_chain_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_chain(monkeypatch, [])

    assert await command_parser.parse_command("open my inbox") is None


@pytest.mark.parametrize("text", ["", "   ", "!!!"])
def test_blank_text_has_no_pattern_match(text: str) -> None:
    assert command_parser._parse_with_patterns(text) is None
