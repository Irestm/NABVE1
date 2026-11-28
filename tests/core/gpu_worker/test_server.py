from __future__ import annotations

import io
import os
import threading
import time
from types import ModuleType
from typing import Any

import pytest

from core.gpu_worker import server
from core.gpu_worker.context import WorkerContext
from core.gpu_worker.protocol import (
    GPU_ALLOWED_ENV,
    PARENT_PID_ENV,
    SHUTDOWN_OP,
    ProtocolError,
    WorkerReady,
    WorkerRequest,
    WorkerResponse,
    read_frame,
    write_frame,
)
from tests.core.gpu_worker import fake_operations


class _ExitCalled(Exception):
    def __init__(self, code: int) -> None:
        super().__init__(code)
        self.code = code


def _raise_exit(code: int) -> None:
    raise _ExitCalled(code)


class _RecordingWriter:
    def __init__(self) -> None:
        self.messages: list[object] = []
        self._lock = threading.Lock()

    def send(self, message: object) -> None:
        with self._lock:
            self.messages.append(message)


class _BrokenStream(io.BytesIO):
    def write(self, data: Any) -> int:
        raise BrokenPipeError("parent went away")


def _frames(*messages: object) -> io.BytesIO:
    stream = io.BytesIO()
    for message in messages:
        write_frame(stream, message)
    stream.seek(0)
    return stream


def _read_all(stream: io.BytesIO) -> list[object]:
    stream.seek(0)
    messages: list[object] = []
    while True:
        message = read_frame(stream)
        if message is None:
            return messages
        messages.append(message)


def _wait_for(writer: _RecordingWriter, count: int, timeout: float = 5.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and len(writer.messages) < count:
        time.sleep(0.01)


def _responses(writer: _RecordingWriter) -> dict[int, WorkerResponse]:
    return {m.request_id: m for m in writer.messages if isinstance(m, WorkerResponse)}


def test_frame_round_trip_preserves_messages() -> None:
    request = WorkerRequest(7, "echo", {"value": [1, 2]})
    stream = _frames(request, WorkerReady(pid=1, device="cpu"))

    assert read_frame(stream) == request
    assert read_frame(stream) == WorkerReady(pid=1, device="cpu")
    assert read_frame(stream) is None


def test_truncated_header_raises_protocol_error() -> None:
    with pytest.raises(ProtocolError):
        read_frame(io.BytesIO(b"\x00\x00\x00"))


def test_truncated_payload_raises_protocol_error() -> None:
    full = _frames(WorkerRequest(1, "echo")).getvalue()

    with pytest.raises(ProtocolError):
        read_frame(io.BytesIO(full[:-3]))


def test_header_without_payload_raises_protocol_error() -> None:
    full = _frames(WorkerRequest(1, "echo")).getvalue()

    with pytest.raises(ProtocolError):
        read_frame(io.BytesIO(full[:8]))


def test_execute_sends_result_of_known_operation() -> None:
    writer = _RecordingWriter()
    request = WorkerRequest(3, "echo", {"value": "hi"})

    server._execute(fake_operations.OPERATIONS, WorkerContext(gpu_allowed=False), request, writer)  # type: ignore[arg-type]

    assert writer.messages == [WorkerResponse(3, ok=True, result="hi")]


def test_execute_reports_unknown_operation_as_key_error() -> None:
    writer = _RecordingWriter()

    server._execute({}, WorkerContext(gpu_allowed=False), WorkerRequest(4, "nope"), writer)  # type: ignore[arg-type]

    response = writer.messages[0]
    assert isinstance(response, WorkerResponse)
    assert response.request_id == 4
    assert response.ok is False
    assert response.error_type == "KeyError"
    assert "nope" in (response.error or "")


def test_execute_turns_operation_exception_into_error_response() -> None:
    writer = _RecordingWriter()
    request = WorkerRequest(5, "fail")

    server._execute(fake_operations.OPERATIONS, WorkerContext(gpu_allowed=False), request, writer)  # type: ignore[arg-type]

    assert writer.messages == [WorkerResponse(5, ok=False, error="bad input", error_type="ValueError")]


def test_execute_catches_base_exceptions_too() -> None:
    writer = _RecordingWriter()

    def interrupt(context: WorkerContext, args: dict[str, Any]) -> None:
        raise KeyboardInterrupt("stop")

    server._execute({"op": interrupt}, WorkerContext(gpu_allowed=False), WorkerRequest(6, "op"), writer)  # type: ignore[arg-type]

    response = writer.messages[0]
    assert isinstance(response, WorkerResponse)
    assert response.ok is False
    assert response.error_type == "KeyboardInterrupt"


def test_execute_passes_context_and_args_to_operation() -> None:
    writer = _RecordingWriter()
    context = WorkerContext(gpu_allowed=True)
    seen: list[tuple[WorkerContext, dict[str, Any]]] = []

    def op(ctx: WorkerContext, args: dict[str, Any]) -> str:
        seen.append((ctx, args))
        return "done"

    server._execute({"op": op}, context, WorkerRequest(1, "op", {"k": 1}), writer)  # type: ignore[arg-type]

    assert seen == [(context, {"k": 1})]
    assert writer.messages == [WorkerResponse(1, ok=True, result="done")]


def test_response_writer_writes_frames() -> None:
    stream = io.BytesIO()
    writer = server._ResponseWriter(stream)

    writer.send(WorkerResponse(1, ok=True, result=5))
    writer.send(WorkerReady(pid=2, device="cuda"))

    assert _read_all(stream) == [WorkerResponse(1, ok=True, result=5), WorkerReady(pid=2, device="cuda")]


def test_response_writer_exits_when_parent_pipe_is_broken(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server.os, "_exit", _raise_exit)
    writer = server._ResponseWriter(_BrokenStream())

    with pytest.raises(_ExitCalled) as caught:
        writer.send(WorkerResponse(1, ok=True))

    assert caught.value.code == 0


def test_serve_announces_ready_with_device_and_handles_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(GPU_ALLOWED_ENV, "1")
    writer = _RecordingWriter()
    stream = _frames(WorkerRequest(1, "echo", {"value": 10}), WorkerRequest(2, "fail"), WorkerRequest(3, "missing"))

    server.serve(fake_operations, stream, writer)  # type: ignore[arg-type]
    _wait_for(writer, 4)

    ready = writer.messages[0]
    assert isinstance(ready, WorkerReady)
    assert ready.device == "cuda"
    assert ready.pid == os.getpid()
    responses = _responses(writer)
    assert responses[1] == WorkerResponse(1, ok=True, result=10)
    assert responses[2].error_type == "ValueError"
    assert responses[3].error_type == "KeyError"


def test_serve_reports_cpu_when_gpu_not_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(GPU_ALLOWED_ENV, "0")
    writer = _RecordingWriter()

    server.serve(fake_operations, _frames(WorkerRequest(1, "env")), writer)  # type: ignore[arg-type]
    _wait_for(writer, 2)

    ready = writer.messages[0]
    assert isinstance(ready, WorkerReady)
    assert ready.device == "cpu"
    assert _responses(writer)[1].result["gpu_allowed"] is False


def test_serve_ignores_non_request_messages(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(GPU_ALLOWED_ENV, raising=False)
    writer = _RecordingWriter()
    stream = _frames({"op": "echo"}, "garbage", WorkerRequest(9, "echo", {"value": 1}))

    server.serve(fake_operations, stream, writer)  # type: ignore[arg-type]
    _wait_for(writer, 2)

    assert list(_responses(writer)) == [9]


def test_serve_stops_at_shutdown_and_skips_later_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(GPU_ALLOWED_ENV, raising=False)
    writer = _RecordingWriter()
    stream = _frames(WorkerRequest(1, SHUTDOWN_OP), WorkerRequest(2, "echo", {"value": 1}))

    server.serve(fake_operations, stream, writer)  # type: ignore[arg-type]
    time.sleep(0.05)

    assert len(writer.messages) == 1
    assert isinstance(writer.messages[0], WorkerReady)


def test_serve_returns_on_closed_pipe(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(GPU_ALLOWED_ENV, raising=False)
    writer = _RecordingWriter()

    server.serve(fake_operations, io.BytesIO(), writer)  # type: ignore[arg-type]

    assert len(writer.messages) == 1


def test_serve_propagates_protocol_error_on_truncated_frame(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(GPU_ALLOWED_ENV, raising=False)
    writer = _RecordingWriter()
    raw = _frames(WorkerRequest(1, "echo")).getvalue()

    with pytest.raises(ProtocolError):
        server.serve(fake_operations, io.BytesIO(raw[:-2]), writer)  # type: ignore[arg-type]


def test_guard_parent_without_parent_env_allows_start(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(PARENT_PID_ENV, raising=False)
    signals: list[int] = []
    monkeypatch.setattr(server, "set_parent_death_signal", lambda signum: signals.append(signum))

    assert server._guard_parent() is True
    assert signals == []


def test_guard_parent_ignores_non_numeric_parent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(PARENT_PID_ENV, "abc")
    signals: list[int] = []
    monkeypatch.setattr(server, "set_parent_death_signal", lambda signum: signals.append(signum))

    assert server._guard_parent() is True
    assert signals == []


def test_guard_parent_refuses_when_parent_already_changed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(PARENT_PID_ENV, "12345")
    monkeypatch.setattr(server, "set_parent_death_signal", lambda signum: True)
    monkeypatch.setattr(server.os, "getppid", lambda: 1)
    started: list[int] = []

    class _FakeWatcher:
        def __init__(self, parent: int, on_change: object, interval_seconds: float) -> None:
            started.append(parent)

        def start(self) -> None:
            started.append(-1)

    monkeypatch.setattr(server, "ParentWatcher", _FakeWatcher)

    assert server._guard_parent() is False
    assert started == []


def test_guard_parent_starts_watcher_for_live_parent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(PARENT_PID_ENV, "4242")
    signals: list[int] = []
    monkeypatch.setattr(server, "set_parent_death_signal", lambda signum: signals.append(signum))
    monkeypatch.setattr(server.os, "getppid", lambda: 4242)
    started: list[tuple[int, float]] = []

    class _FakeWatcher:
        def __init__(self, parent: int, on_change: object, interval_seconds: float) -> None:
            self._parent = parent
            self._interval = interval_seconds

        def start(self) -> None:
            started.append((self._parent, self._interval))

    monkeypatch.setattr(server, "ParentWatcher", _FakeWatcher)

    assert server._guard_parent() is True
    assert started == [(4242, 1.0)]
    assert signals == [server.signal.SIGTERM]


def _patch_main(monkeypatch: pytest.MonkeyPatch, guard: bool, out: io.BytesIO, incoming: io.BytesIO) -> None:
    monkeypatch.setattr(server.logging, "basicConfig", lambda **kwargs: None)
    monkeypatch.setattr(server, "_claim_protocol_streams", lambda: (incoming, out))
    monkeypatch.setattr(server, "_guard_parent", lambda: guard)
    monkeypatch.setattr(server.os, "_exit", _raise_exit)


def test_main_exits_zero_after_clean_shutdown(monkeypatch: pytest.MonkeyPatch) -> None:
    out = io.BytesIO()
    _patch_main(monkeypatch, True, out, _frames(WorkerRequest(1, SHUTDOWN_OP)))

    with pytest.raises(_ExitCalled) as caught:
        server.main(["server", "tests.core.gpu_worker.fake_operations"])

    assert caught.value.code == 0
    messages = _read_all(out)
    assert len(messages) == 1
    assert isinstance(messages[0], WorkerReady)


def test_main_exits_zero_without_serving_when_parent_guard_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    out = io.BytesIO()
    _patch_main(monkeypatch, False, out, io.BytesIO())

    with pytest.raises(_ExitCalled) as caught:
        server.main(["server", "tests.core.gpu_worker.fake_operations"])

    assert caught.value.code == 0
    assert out.getvalue() == b""


def test_main_exits_one_when_operations_module_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    out = io.BytesIO()
    _patch_main(monkeypatch, True, out, io.BytesIO())

    with pytest.raises(_ExitCalled) as caught:
        server.main(["server", "tests.core.gpu_worker.does_not_exist"])

    assert caught.value.code == 1


def test_main_exits_one_when_primary_device_probe_crashes(monkeypatch: pytest.MonkeyPatch) -> None:
    out = io.BytesIO()
    _patch_main(monkeypatch, True, out, io.BytesIO())
    broken = ModuleType("broken_ops")
    broken.OPERATIONS = {}  # type: ignore[attr-defined]

    def primary_device(context: WorkerContext) -> str:
        raise RuntimeError("no device")

    broken.primary_device = primary_device  # type: ignore[attr-defined]
    monkeypatch.setattr(server.importlib, "import_module", lambda name: broken)

    with pytest.raises(_ExitCalled) as caught:
        server.main(["server", "broken_ops"])

    assert caught.value.code == 1
