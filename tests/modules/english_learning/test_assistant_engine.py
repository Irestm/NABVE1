from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import pytest

from modules.ai_bridge.providers.base import (
    AIResult,
    AllProvidersFailed,
    ChatMessage,
    ProviderHealth,
    ProviderRateLimited,
    ProviderUnavailable,
)
from modules.english_learning import assistant_engine
from modules.english_learning.assistant_engine import (
    MASK,
    AnswerGuard,
    looks_like_json,
    parse_action,
    sse,
    stream_reply,
)


_YO_BUG = pytest.mark.xfail(
    reason=(
        "BUG: modules/english_learning/assistant_engine.py:57 — цепочка replace('е','[её]') затем "
        "replace('ё','[её]') переписывает уже вставленный класс в '[е[её]]', регэксп ломается, и любой "
        "запрещённый термин с буквой 'е'/'Е' (например перевод 'дерево') не маскируется — ответ утекает в чат"
    ),
    strict=True,
)


class _CompleteProvider:
    experimental = False

    def __init__(self, name: str, reply: str | Exception) -> None:
        self.name = name
        self._reply = reply
        self.calls: list[tuple[list[ChatMessage], int]] = []

    def is_ready(self) -> bool:
        return True

    async def complete(
        self, messages: list[ChatMessage], *, json_schema: dict[str, Any] | None = None, max_tokens: int
    ) -> AIResult:
        self.calls.append((messages, max_tokens))
        if isinstance(self._reply, Exception):
            raise self._reply
        return AIResult(text=self._reply, provider_name=self.name)

    async def health(self) -> ProviderHealth:
        return ProviderHealth(name=self.name, status="ok")


class _StreamProvider(_CompleteProvider):
    def __init__(self, name: str, deltas: list[str], error: Exception | None = None) -> None:
        super().__init__(name, "unused")
        self._deltas = deltas
        self._error = error
        self.stream_calls: list[int] = []

    async def stream(self, messages: list[ChatMessage], *, max_tokens: int) -> AsyncIterator[str]:
        self.stream_calls.append(max_tokens)
        for delta in self._deltas:
            yield delta
        if self._error is not None:
            raise self._error


class _Router:
    def __init__(self, providers: list[Any]) -> None:
        self._providers = providers
        self.kinds: list[str] = []

    def chain(self, kind: str) -> list[Any]:
        self.kinds.append(kind)
        return self._providers


_MESSAGES: list[ChatMessage] = [{"role": "user", "content": "hi"}]


async def _collect(router: _Router | None, max_tokens: int = 64) -> list[str]:
    return [delta async for delta in stream_reply(_MESSAGES, max_tokens, router)]  # type: ignore[arg-type]


async def test_streaming_provider_yields_deltas() -> None:
    provider = _StreamProvider("stream", ["Hel", "lo"])
    router = _Router([provider, _CompleteProvider("never", "x")])

    assert await _collect(router, 32) == ["Hel", "lo"]
    assert provider.stream_calls == [32]
    assert router.kinds == ["default"]


async def test_non_streaming_provider_yields_single_chunk() -> None:
    provider = _CompleteProvider("plain", "full answer")

    assert await _collect(_Router([provider])) == ["full answer"]
    assert provider.calls == [(_MESSAGES, 64)]


async def test_falls_back_on_errors_before_first_delta() -> None:
    limited = _CompleteProvider("limited", ProviderRateLimited("limited", "429"))
    crashing = _StreamProvider("crashing", [], error=KeyError("boom"))
    good = _CompleteProvider("good", "ok")

    assert await _collect(_Router([limited, crashing, good])) == ["ok"]


async def test_error_after_streaming_started_is_raised() -> None:
    broken = _StreamProvider("broken", ["part"], error=ProviderUnavailable("broken", "dropped"))
    backup = _CompleteProvider("backup", "never used")
    received: list[str] = []

    with pytest.raises(ProviderUnavailable):
        async for delta in stream_reply(_MESSAGES, 64, _Router([broken, backup])):  # type: ignore[arg-type]
            received.append(delta)

    assert received == ["part"]
    assert backup.calls == []


async def test_unexpected_error_after_start_is_raised() -> None:
    broken = _StreamProvider("broken", ["part"], error=ValueError("decoder"))

    with pytest.raises(ValueError, match="decoder"):
        await _collect(_Router([broken]))


async def test_all_failed_collects_reasons() -> None:
    providers = [
        _CompleteProvider("a", ProviderUnavailable("a", "no key")),
        _CompleteProvider("b", RuntimeError("weird")),
    ]

    with pytest.raises(AllProvidersFailed) as excinfo:
        await _collect(_Router(providers))

    assert excinfo.value.failures == [
        ("a", "ProviderUnavailable: a: no key"),
        ("b", "RuntimeError: weird"),
    ]


async def test_empty_chain_fails_immediately() -> None:
    with pytest.raises(AllProvidersFailed, match="no provider is enabled"):
        await _collect(_Router([]))


async def test_default_router_is_used(monkeypatch: pytest.MonkeyPatch) -> None:
    router = _Router([_CompleteProvider("plain", "x")])
    monkeypatch.setattr(assistant_engine, "get_router", lambda: router)

    assert await _collect(None) == ["x"]
    assert router.kinds == ["default"]


def test_sse_format_keeps_unicode() -> None:
    frame = sse("delta", {"text": "привет"})

    assert frame.startswith("event: delta\ndata: ")
    assert frame.endswith("\n\n")
    assert json.loads(frame.split("data: ", 1)[1]) == {"text": "привет"}
    assert "привет" in frame


def test_guard_without_terms_is_transparent() -> None:
    guard = AnswerGuard(["", " ", "a"])

    assert guard.feed("abc") == "abc"
    assert guard.flush() == ""
    assert guard.masked is False


def test_guard_holds_tail_and_flushes() -> None:
    guard = AnswerGuard(["кот"])

    first = guard.feed("Это ")
    second = guard.feed("кот и собака")
    rest = guard.flush()

    assert first + second + rest == f"Это {MASK} и собака"
    assert guard.masked is True


@pytest.mark.parametrize(
    ("terms", "text", "expected"),
    [
        (["ёлка"], "Это елка.", f"Это {MASK}."),
        pytest.param(["елка"], "ЁЛКА!", f"{MASK}!", marks=_YO_BUG),
        pytest.param(["дерево"], "это дерево тут", f"это {MASK} тут", marks=_YO_BUG),
        pytest.param(["Ель"], "ель", MASK, marks=_YO_BUG),
        (["give up"], "never give   up now", f"never {MASK} now"),
        (["run"], "running is fine", "running is fine"),
        (["give", "give up"], "give up", MASK),
        (["a+b"], "x a+b y", f"x {MASK} y"),
    ],
)
def test_guard_masks_whole_words(terms: list[str], text: str, expected: str) -> None:
    guard = AnswerGuard(terms)

    assert guard.feed(text) + guard.flush() == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('```json\n{"action": "set_level", "level": "B2"}\n```', {"action": "set_level", "level": "B2"}),
        ('```\n{"action": "difficulty_check"}\n```', {"action": "difficulty_check"}),
        ('{"action": "set_level", "level": "A2"} trailing words', {"action": "set_level", "level": "A2"}),
        ('{"action": "set_level", broken', None),
        ("[1, 2]", None),
        ('{"level": "B1"}', None),
        ("", None),
    ],
)
def test_parse_action_variants(text: str, expected: dict[str, Any] | None) -> None:
    assert parse_action(text) == expected


@pytest.mark.parametrize(
    ("prefix", "expected"),
    [("", None), ("   ", None), ("  {", True), ("```", True), ("Hello", False)],
)
def test_looks_like_json(prefix: str, expected: bool | None) -> None:
    assert looks_like_json(prefix) is expected
