from __future__ import annotations

import asyncio
import json
import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from modules.ai_bridge.providers import anthropic_api, gemini_api, openai_compatible
from modules.ai_bridge.providers.anthropic_api import AnthropicApiProvider
from modules.ai_bridge.providers.gemini_api import GeminiApiProvider
from modules.ai_bridge.providers.openai_api import OpenAIApiProvider
from modules.ai_bridge.quota_tracker import QuotaTracker
from modules.ai_bridge.state_store import StateStore

_REPLY = {
    "id": "reply",
    "object": "chat.completion",
    "created": 0,
    "model": "test",
    "type": "message",
    "role": "assistant",
    "content": [{"type": "text", "text": "ответ"}],
    "stop_reason": "end_turn",
    "usage": {"input_tokens": 1, "output_tokens": 1, "prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
    "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "ответ"}}],
    "candidates": [{"content": {"role": "model", "parts": [{"text": "ответ"}]}}],
}


class _KeepAliveHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        body = json.dumps(_REPLY).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        return


@pytest.fixture
def server_url(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _KeepAliveHandler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    for module in (anthropic_api, gemini_api, openai_compatible):
        monkeypatch.setattr(module, "read_key", lambda name: "key")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", url)
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", url)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setattr(OpenAIApiProvider, "base_url", url)
    monkeypatch.setattr(openai_compatible, "_MAX_RETRIES", 0)
    monkeypatch.setattr(anthropic_api, "_MAX_RETRIES", 0)
    yield url
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize(
    "build",
    [
        lambda quota: AnthropicApiProvider("test"),
        lambda quota: GeminiApiProvider("test", quota),
        lambda quota: OpenAIApiProvider("test"),
    ],
    ids=["anthropic", "gemini", "openai"],
)
def test_provider_survives_a_new_event_loop_per_call(
    server_url: str, tmp_path: Any, build: Callable[[QuotaTracker], Any]
) -> None:
    """Every voice command runs in its own asyncio.run, so a provider must
    not carry a pooled connection from one event loop into the next."""
    provider = build(QuotaTracker(daily_store=StateStore(db_path=tmp_path / "quota.db")))
    messages: list[Any] = [{"role": "user", "content": "вопрос"}]

    replies = [asyncio.run(provider.complete(messages, max_tokens=10)).text for _ in range(3)]

    assert replies == ["ответ"] * 3
