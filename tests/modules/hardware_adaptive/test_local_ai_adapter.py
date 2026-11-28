from __future__ import annotations

import types
from collections.abc import Iterator
from typing import Any

import pytest

from modules.hardware_adaptive import local_ai
from modules.hardware_adaptive.local_ai import LocalEngineAdapter
from modules.hardware_adaptive.model_tiers import TIER_NONE


class _FakeEngine:
    def __init__(self, *, loaded: bool = True, failures: int = 0, load_error: Exception | None = None) -> None:
        self.is_loaded = loaded
        self.failures = failures
        self.load_error = load_error
        self.loads: list[str] = []
        self.unloads: int = 0
        self.generated: list[str] = []
        self.chats: list[tuple[list[dict[str, str]], dict[str, Any] | None, int]] = []

    def load_model(self, tier: str) -> None:
        self.loads.append(tier)
        if self.load_error is not None:
            raise self.load_error
        self.is_loaded = True

    def unload(self) -> None:
        self.unloads += 1
        self.is_loaded = False

    def _maybe_fail(self) -> None:
        if self.failures > 0:
            self.failures -= 1
            self.is_loaded = False
            raise RuntimeError("model unloaded")

    def generate(self, text: str) -> str:
        self._maybe_fail()
        self.generated.append(text)
        return f"reply:{text}"

    def generate_stream(self, text: str) -> Iterator[str]:
        self._maybe_fail()
        yield from ["Hel", "lo"]

    def chat(self, messages: list[dict[str, str]], *, json_schema: dict[str, Any] | None, max_tokens: int) -> str:
        self._maybe_fail()
        self.chats.append((messages, json_schema, max_tokens))
        return "chat-reply"

    def chat_stream(self, messages: list[dict[str, str]], *, max_tokens: int) -> Iterator[str]:
        self._maybe_fail()
        yield from ["a", "b", "c"]


class _BrokenStreamEngine(_FakeEngine):
    def generate_stream(self, text: str) -> Iterator[str]:
        yield "partial"
        raise ValueError("decoder crashed")

    def chat_stream(self, messages: list[dict[str, str]], *, max_tokens: int) -> Iterator[str]:
        raise ValueError("bad messages")
        yield ""


@pytest.fixture(autouse=True)
def _reset_module_state(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(local_ai, "_engine", None)
    monkeypatch.setattr(local_ai, "_adapter", None)
    monkeypatch.setattr(local_ai, "_unavailable_reason", None)
    monkeypatch.setattr(local_ai, "_initialized", False)
    monkeypatch.setattr(local_ai, "_last_used_at", 0.0)
    monkeypatch.setattr(local_ai, "_idle_watcher_started", False)


async def test_send_prompt_generates_and_touches() -> None:
    engine = _FakeEngine()
    adapter = LocalEngineAdapter(engine, "small")  # type: ignore[arg-type]

    assert await adapter.send_prompt("привет") == "reply:привет"
    assert adapter.tier == "small"
    assert adapter.name == "local"
    assert engine.loads == []
    assert local_ai._last_used_at > 0.0


async def test_send_prompt_reloads_idle_unloaded_model() -> None:
    engine = _FakeEngine(loaded=False)
    adapter = LocalEngineAdapter(engine, "medium")  # type: ignore[arg-type]

    assert await adapter.send_prompt("q") == "reply:q"
    assert engine.loads == ["medium"]


async def test_send_prompt_retries_once_after_unload_race() -> None:
    engine = _FakeEngine(failures=1)
    adapter = LocalEngineAdapter(engine, "small")  # type: ignore[arg-type]

    assert await adapter.send_prompt("q") == "reply:q"
    assert engine.loads == ["small"]


async def test_send_prompt_second_failure_propagates() -> None:
    engine = _FakeEngine(failures=2)
    adapter = LocalEngineAdapter(engine, "small")  # type: ignore[arg-type]

    with pytest.raises(RuntimeError, match="model unloaded"):
        await adapter.send_prompt("q")


async def test_stream_prompt_yields_deltas_in_order() -> None:
    adapter = LocalEngineAdapter(_FakeEngine(), "small")  # type: ignore[arg-type]

    assert [delta async for delta in adapter.stream_prompt("q")] == ["Hel", "lo"]


async def test_stream_prompt_retries_after_unload_race() -> None:
    engine = _FakeEngine(failures=1)
    adapter = LocalEngineAdapter(engine, "small")  # type: ignore[arg-type]

    assert [delta async for delta in adapter.stream_prompt("q")] == ["Hel", "lo"]
    assert engine.loads == ["small"]


async def test_stream_prompt_forwards_engine_error_after_partial_output() -> None:
    adapter = LocalEngineAdapter(_BrokenStreamEngine(), "small")  # type: ignore[arg-type]
    received: list[str] = []

    with pytest.raises(ValueError, match="decoder crashed"):
        async for delta in adapter.stream_prompt("q"):
            received.append(delta)
    assert received == ["partial"]


async def test_chat_passes_schema_and_max_tokens() -> None:
    engine = _FakeEngine()
    adapter = LocalEngineAdapter(engine, "small")  # type: ignore[arg-type]
    messages = [{"role": "user", "content": "hi"}]
    schema: dict[str, Any] = {"type": "object"}

    assert await adapter.chat(messages, json_schema=schema, max_tokens=64) == "chat-reply"
    assert engine.chats == [(messages, schema, 64)]


async def test_chat_retries_after_unload_race() -> None:
    engine = _FakeEngine(failures=1)
    adapter = LocalEngineAdapter(engine, "small")  # type: ignore[arg-type]

    assert await adapter.chat([{"role": "user", "content": "x"}]) == "chat-reply"
    assert engine.loads == ["small"]
    assert engine.chats[0][2] == 512


async def test_chat_stream_yields_and_retries() -> None:
    engine = _FakeEngine(failures=1)
    adapter = LocalEngineAdapter(engine, "small")  # type: ignore[arg-type]

    assert [delta async for delta in adapter.chat_stream([], max_tokens=8)] == ["a", "b", "c"]
    assert engine.loads == ["small"]


async def test_chat_stream_forwards_non_runtime_error() -> None:
    adapter = LocalEngineAdapter(_BrokenStreamEngine(), "small")  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="bad messages"):
        async for _ in adapter.chat_stream([]):
            pass


def test_initialize_without_supported_gpu(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(local_ai, "detect_hardware", lambda: "cpu-only")
    monkeypatch.setattr(local_ai, "select_tier", lambda profile: TIER_NONE)

    def _no_engine() -> None:
        raise AssertionError("engine must not be created without a GPU tier")

    monkeypatch.setattr(local_ai, "LocalInferenceEngine", _no_engine)

    assert local_ai.get_adapter() is None
    reason = local_ai.unavailable_reason()
    assert reason is not None and "cpu-only" in reason


def test_initialize_load_failure_reports_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = _FakeEngine(loaded=False, load_error=ConnectionError("ollama down"))
    monkeypatch.setattr(local_ai, "detect_hardware", lambda: "rtx")
    monkeypatch.setattr(local_ai, "select_tier", lambda profile: "medium")
    monkeypatch.setattr(local_ai, "LocalInferenceEngine", lambda: engine)
    monkeypatch.setattr(local_ai, "_start_idle_watcher", lambda: pytest.fail("watcher must not start"))

    assert local_ai.get_adapter() is None
    reason = local_ai.unavailable_reason()
    assert reason is not None and "medium" in reason and "ollama down" in reason


def test_initialize_success_is_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = _FakeEngine(loaded=False)
    detections: list[int] = []
    watchers: list[int] = []

    def _detect() -> str:
        detections.append(1)
        return "rtx"

    monkeypatch.setattr(local_ai, "detect_hardware", _detect)
    monkeypatch.setattr(local_ai, "select_tier", lambda profile: "small")
    monkeypatch.setattr(local_ai, "LocalInferenceEngine", lambda: engine)
    monkeypatch.setattr(local_ai, "_start_idle_watcher", lambda: watchers.append(1))

    adapter = local_ai.get_adapter()
    assert adapter is not None and adapter.tier == "small"
    assert local_ai.get_adapter() is adapter
    assert local_ai.unavailable_reason() is None
    assert engine.loads == ["small"]
    assert detections == [1]
    assert watchers == [1]


def test_start_idle_watcher_only_once(monkeypatch: pytest.MonkeyPatch) -> None:
    started: list[str] = []

    class _Thread:
        def __init__(self, target: Any, daemon: bool, name: str) -> None:
            assert daemon is True
            started.append(name)

        def start(self) -> None:
            pass

    monkeypatch.setattr(local_ai.threading, "Thread", _Thread)

    local_ai._start_idle_watcher()
    local_ai._start_idle_watcher()

    assert started == ["local-model-idle-watcher"]


class _StopWatcher(BaseException):
    pass


def _fake_time(monkeypatch: pytest.MonkeyPatch, now: float, ticks: int) -> None:
    remaining = [ticks]

    def _sleep(seconds: float) -> None:
        assert seconds == local_ai._IDLE_CHECK_INTERVAL_SECONDS
        if remaining[0] == 0:
            raise _StopWatcher()
        remaining[0] -= 1

    monkeypatch.setattr(local_ai, "time", types.SimpleNamespace(sleep=_sleep, monotonic=lambda: now))


@pytest.mark.parametrize(
    ("idle_seconds", "loaded", "expected_unloads"),
    [
        (local_ai._IDLE_UNLOAD_SECONDS, True, 1),
        (local_ai._IDLE_UNLOAD_SECONDS - 1, True, 0),
        (local_ai._IDLE_UNLOAD_SECONDS * 2, False, 0),
    ],
)
def test_idle_watcher_unloads_only_when_idle(
    monkeypatch: pytest.MonkeyPatch, idle_seconds: float, loaded: bool, expected_unloads: int
) -> None:
    engine = _FakeEngine(loaded=loaded)
    monkeypatch.setattr(local_ai, "_engine", engine)
    monkeypatch.setattr(local_ai, "_last_used_at", 1000.0)
    _fake_time(monkeypatch, 1000.0 + idle_seconds, ticks=1)

    with pytest.raises(_StopWatcher):
        local_ai._idle_watcher()

    assert engine.unloads == expected_unloads


def test_idle_watcher_survives_unload_error(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []

    class _Exploding(_FakeEngine):
        def unload(self) -> None:
            calls.append(1)
            raise OSError("ollama gone")

    monkeypatch.setattr(local_ai, "_engine", _Exploding())
    monkeypatch.setattr(local_ai, "_last_used_at", 0.0)
    _fake_time(monkeypatch, 10_000.0, ticks=2)

    with pytest.raises(_StopWatcher):
        local_ai._idle_watcher()

    assert calls == [1, 1]
