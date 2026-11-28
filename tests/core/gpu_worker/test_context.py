from __future__ import annotations

import threading
import time

import pytest

from core.gpu_worker.context import WorkerContext


def test_gpu_allowed_flag_is_exposed() -> None:
    assert WorkerContext(gpu_allowed=True).gpu_allowed is True
    assert WorkerContext(gpu_allowed=False).gpu_allowed is False


def test_cached_calls_factory_once_per_key() -> None:
    context = WorkerContext(gpu_allowed=False)
    calls: list[str] = []

    def factory() -> str:
        calls.append("x")
        return f"value-{len(calls)}"

    assert context.cached("a", factory) == "value-1"
    assert context.cached("a", factory) == "value-1"
    assert calls == ["x"]


def test_cached_keeps_values_separate_per_key() -> None:
    context = WorkerContext(gpu_allowed=False)

    assert context.cached(("whisper", "small"), lambda: 1) == 1
    assert context.cached(("whisper", "base"), lambda: 2) == 2
    assert context.cached(("whisper", "small"), lambda: 3) == 1


def test_failed_factory_is_not_cached_and_can_be_retried() -> None:
    context = WorkerContext(gpu_allowed=False)

    def broken() -> int:
        raise RuntimeError("load failed")

    with pytest.raises(RuntimeError, match="load failed"):
        context.cached("model", broken)
    assert context.cached("model", lambda: 42) == 42


def test_concurrent_callers_share_a_single_factory_run() -> None:
    context = WorkerContext(gpu_allowed=True)
    calls: list[int] = []
    calls_lock = threading.Lock()
    results: list[object] = []

    def slow_factory() -> object:
        with calls_lock:
            calls.append(1)
        time.sleep(0.05)
        return object()

    def worker() -> None:
        results.append(context.cached("shared", slow_factory))

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5.0)

    assert len(calls) == 1
    assert len(results) == 8
    assert all(result is results[0] for result in results)


def test_slow_factory_for_one_key_does_not_block_another_key() -> None:
    context = WorkerContext(gpu_allowed=True)
    started = threading.Event()
    release = threading.Event()

    def blocking_factory() -> str:
        started.set()
        release.wait(5.0)
        return "slow"

    thread = threading.Thread(target=lambda: context.cached("slow", blocking_factory))
    thread.start()
    assert started.wait(5.0)
    try:
        assert context.cached("fast", lambda: "fast") == "fast"
    finally:
        release.set()
        thread.join(timeout=5.0)
    assert context.cached("slow", lambda: "other") == "slow"
