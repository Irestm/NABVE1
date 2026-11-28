from __future__ import annotations

import sys
import types
from pathlib import Path
from typing import Any

import pytest

import modules.ai_bridge.providers.experimental.base as base_module
from modules.ai_bridge.providers.experimental.base import BrowserProviderAdapter


class _Adapter(BrowserProviderAdapter):
    name = "fake"
    url = "https://chat.example.com/app"
    profile_dirname = "fake_profile"
    prompt_box_selectors = ("textarea", "[contenteditable='true']")
    response_block_selectors = (".missing", ".response")
    limit_markers = ("Daily Limit",)

    def __init__(self) -> None:
        super().__init__()
        self.fast_mode_calls: int = 0
        self.fast_mode_error: Exception | None = None

    async def _ensure_fast_mode(self, page: Any) -> None:
        self.fast_mode_calls += 1
        if self.fast_mode_error is not None:
            raise self.fast_mode_error

    def _describe(self) -> str:
        return "Fake"


class _ResponseLocator:
    def __init__(self, page: "_Page") -> None:
        self._page = page
        self.last = self

    async def count(self) -> int:
        return len(self._page.responses)

    async def inner_text(self) -> str:
        if self._page.ever_changing:
            self._page.reads += 1
            return f"chunk {self._page.reads}"
        if self._page.stream:
            return self._page.stream.pop(0)
        return self._page.responses[-1]


class _EmptyLocator:
    async def count(self) -> int:
        return 0


class _BodyLocator:
    def __init__(self, page: "_Page") -> None:
        self._page = page

    async def inner_text(self) -> str:
        if self._page.body_error:
            raise RuntimeError("page crashed")
        return self._page.body


class _PromptBox:
    def __init__(self, page: "_Page") -> None:
        self._page = page

    async def click(self) -> None:
        self._page.events.append("box.click")

    async def fill(self, text: str) -> None:
        self._page.events.append(f"box.fill:{text}")

    async def press(self, key: str) -> None:
        self._page.events.append(f"box.press:{key}")
        self._page.on_submit()


class _PromptLocator:
    def __init__(self, page: "_Page") -> None:
        self.first = _PromptBox(page)


class _SendButtonHandle:
    def __init__(self, page: "_Page") -> None:
        self._page = page

    async def is_enabled(self) -> bool:
        return self._page.send_enabled

    async def click(self) -> None:
        self._page.events.append("send.click")
        self._page.on_submit()


class _SendButton:
    def __init__(self, page: "_Page") -> None:
        self._page = page
        self.first = _SendButtonHandle(page)

    async def count(self) -> int:
        return 1 if self._page.has_send_button else 0


class _Cdp:
    def __init__(self, page: "_Page") -> None:
        self._page = page

    async def send(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._page.cdp_calls.append((method, params))
        if self._page.cdp_error:
            raise RuntimeError("cdp detached")
        return {"windowId": 7}


class _Page:
    def __init__(self, url: str = "about:blank") -> None:
        self.url = url
        self.closed = False
        self.events: list[str] = []
        self.responses: list[str] = ["old answer"]
        self.stream: list[str] = []
        self.reply: str = "new answer"
        self.reply_stream: list[str] = []
        self.produce_reply: bool = True
        self.has_send_button: bool = True
        self.send_enabled: bool = True
        self.body: str = ""
        self.body_error: bool = False
        self.visible_selectors: set[str] = {"textarea"}
        self.cdp_calls: list[tuple[str, dict[str, Any] | None]] = []
        self.cdp_error: bool = False
        self.wait_timeouts: list[int] = []
        self.ever_changing: bool = False
        self.reads: int = 0

    def is_closed(self) -> bool:
        return self.closed

    async def goto(self, url: str, wait_until: str = "") -> None:
        self.events.append(f"goto:{url}")
        self.url = url

    async def wait_for_selector(self, selector: str, timeout: int = 0, state: str = "") -> None:
        self.wait_timeouts.append(timeout)
        if selector not in self.visible_selectors:
            raise TimeoutError(selector)

    def locator(self, selector: str) -> Any:
        if selector == "body":
            return _BodyLocator(self)
        if selector == ".response":
            return _ResponseLocator(self)
        if selector in self.prompt_selectors():
            return _PromptLocator(self)
        return _EmptyLocator()

    def prompt_selectors(self) -> tuple[str, ...]:
        return _Adapter.prompt_box_selectors

    def get_by_role(self, role: str, name: Any = None) -> _SendButton:
        assert role == "button"
        assert name.search("Send message")
        return _SendButton(self)

    def on_submit(self) -> None:
        if self.produce_reply:
            self.responses.append(self.reply)
            self.stream = list(self.reply_stream)

    async def bring_to_front(self) -> None:
        self.events.append("bring_to_front")


class _Context:
    def __init__(self, page: _Page, *, preexisting: bool = True) -> None:
        self.pages: list[_Page] = [page] if preexisting else []
        self._page = page
        self.closed = False
        self.init_scripts: list[str] = []

    async def add_init_script(self, script: str) -> None:
        self.init_scripts.append(script)

    async def new_page(self) -> _Page:
        self.pages.append(self._page)
        return self._page

    async def close(self) -> None:
        self.closed = True

    async def new_cdp_session(self, page: _Page) -> _Cdp:
        return _Cdp(page)


class _BrowserType:
    def __init__(self, name: str, factory: Any) -> None:
        self.name = name
        self._factory = factory
        self.launches: list[dict[str, Any]] = []

    async def launch_persistent_context(self, **kwargs: Any) -> _Context:
        self.launches.append(kwargs)
        return self._factory()


class _Playwright:
    def __init__(self, factory: Any) -> None:
        self.chromium = _BrowserType("chromium", factory)
        self.firefox = _BrowserType("firefox", factory)
        self.stopped = False

    async def stop(self) -> None:
        self.stopped = True


class _Env:
    def __init__(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *, engine: str = "chromium") -> None:
        self.page = _Page()
        self.contexts: list[_Context] = []
        self.playwright = _Playwright(self._new_context)
        self.display: str | None = ":99"
        self.engine = engine
        monkeypatch.setattr(base_module, "PROFILES_DIR", tmp_path / "profiles")
        monkeypatch.setattr(base_module, "resolve_browser_launcher", self._resolve)
        monkeypatch.setattr(base_module.virtual_display, "get_display", self._get_display)
        monkeypatch.setattr(base_module, "RESPONSE_POLL_INTERVAL_SECONDS", 0)
        monkeypatch.delenv("ASSISTANT_AI_BRIDGE_TRY_HEADLESS", raising=False)
        package = types.ModuleType("playwright")
        async_api = types.ModuleType("playwright.async_api")
        setattr(async_api, "async_playwright", lambda: self)
        setattr(package, "async_api", async_api)
        monkeypatch.setitem(sys.modules, "playwright", package)
        monkeypatch.setitem(sys.modules, "playwright.async_api", async_api)

    async def start(self) -> _Playwright:
        return self.playwright

    def _new_context(self) -> _Context:
        context = _Context(self.page)
        self.contexts.append(context)
        return context

    def _resolve(self, playwright: _Playwright) -> tuple[_BrowserType, dict[str, Any]]:
        if self.engine == "firefox":
            return playwright.firefox, {}
        return playwright.chromium, {"channel": "chrome"}

    async def _get_display(self) -> str | None:
        return self.display

    def launches(self) -> list[dict[str, Any]]:
        return self.playwright.chromium.launches + self.playwright.firefox.launches


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> _Env:
    return _Env(monkeypatch, tmp_path)


async def test_first_launch_uses_virtual_display_and_navigates(env: _Env) -> None:
    adapter = _Adapter()

    page = await adapter.open()

    assert page is env.page
    launch = env.launches()[0]
    assert launch["headless"] is False
    assert launch["user_data_dir"] == str(adapter.profile_dir)
    assert launch["viewport"] == {"width": 480, "height": 360}
    assert launch["env"]["DISPLAY"] == ":99"
    assert launch["channel"] == "chrome"
    assert "args" not in launch
    assert adapter.profile_dir.is_dir()
    assert env.contexts[0].init_scripts == [base_module.HIDE_WEBDRIVER_INIT_SCRIPT]
    assert env.page.events == [f"goto:{adapter.url}"]
    assert adapter._on_virtual_display is True
    assert adapter._browser_engine == "chromium"


async def test_reopen_reuses_context_and_skips_goto(env: _Env) -> None:
    adapter = _Adapter()
    await adapter.open()
    await adapter.open()

    assert len(env.launches()) == 1
    assert env.page.events == [f"goto:{adapter.url}"]


async def test_closed_page_is_replaced_from_context(env: _Env) -> None:
    adapter = _Adapter()
    await adapter.open()
    env.page.closed = True

    assert await adapter.open() is env.page
    assert len(env.launches()) == 1


async def test_chromium_without_virtual_display_starts_minimized(env: _Env) -> None:
    env.display = None
    adapter = _Adapter()

    await adapter.open()

    launch = env.launches()[0]
    assert launch["args"] == ["--start-minimized"]
    assert "env" not in launch
    assert adapter._on_virtual_display is False


async def test_firefox_without_virtual_display_gets_no_chromium_args(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    env = _Env(monkeypatch, tmp_path, engine="firefox")
    env.display = None
    adapter = _Adapter()

    await adapter.open()

    launch = env.playwright.firefox.launches[0]
    assert "args" not in launch
    assert adapter._browser_engine == "firefox"


@pytest.mark.parametrize(
    ("env_flag", "marker", "expected"),
    [("1", True, True), ("1", False, False), ("0", True, False)],
)
async def test_headless_only_with_opt_in_and_auth_marker(
    monkeypatch: pytest.MonkeyPatch, env: _Env, env_flag: str, marker: bool, expected: bool
) -> None:
    monkeypatch.setenv("ASSISTANT_AI_BRIDGE_TRY_HEADLESS", env_flag)
    adapter = _Adapter()
    adapter.profile_dir.mkdir(parents=True)
    if marker:
        adapter._auth_marker.touch()

    await adapter.open()

    launch = env.launches()[0]
    assert launch["headless"] is expected
    assert ("env" in launch) is (not expected)


async def test_missing_playwright_raises_runtime_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(base_module, "PROFILES_DIR", tmp_path)
    monkeypatch.setitem(sys.modules, "playwright", None)
    monkeypatch.setitem(sys.modules, "playwright.async_api", None)

    with pytest.raises(RuntimeError, match="playwright is not installed"):
        await _Adapter().open()


async def test_reveal_relaunches_headed_on_real_screen(env: _Env) -> None:
    adapter = _Adapter()
    await adapter.open()

    await adapter.reveal()

    assert env.contexts[0].closed is True
    second = env.launches()[1]
    assert second["viewport"] == {"width": 1280, "height": 800}
    assert "env" not in second
    assert "args" not in second
    assert env.page.events[-1] == "bring_to_front"
    methods = [method for method, _ in env.page.cdp_calls]
    assert methods == [
        "Browser.getWindowForTarget",
        "Browser.setWindowBounds",
        "Browser.getWindowForTarget",
        "Browser.setWindowBounds",
    ]
    assert env.page.cdp_calls[1][1] == {"windowId": 7, "bounds": {"windowState": "normal"}}


async def test_reveal_when_already_headed_does_not_relaunch(env: _Env) -> None:
    env.display = None
    adapter = _Adapter()
    await adapter.open()

    await adapter.reveal()

    assert len(env.launches()) == 1
    assert env.page.events[-1] == "bring_to_front"


async def test_open_with_reveal_flag(env: _Env) -> None:
    adapter = _Adapter()

    await adapter.open(reveal=True)

    assert len(env.launches()) == 2
    assert env.page.events[-1] == "bring_to_front"


async def test_window_bounds_skip_non_chromium_and_swallow_cdp_errors(env: _Env) -> None:
    adapter = _Adapter()
    await adapter.open()
    env.page.cdp_error = True

    await adapter._set_window_bounds({"windowState": "normal"})
    assert len(env.page.cdp_calls) == 1

    adapter._browser_engine = "firefox"
    await adapter._set_window_bounds({"windowState": "normal"})
    assert len(env.page.cdp_calls) == 1


async def test_hide_relaunches_on_virtual_display(env: _Env) -> None:
    adapter = _Adapter()
    await adapter.open(reveal=True)

    await adapter.hide()

    assert len(env.launches()) == 3
    assert env.launches()[-1]["env"]["DISPLAY"] == ":99"
    assert env.contexts[1].closed is True


async def test_send_prompt_full_flow_uses_send_button(env: _Env) -> None:
    adapter = _Adapter()
    env.page.reply_stream = ["new", "new ans", "new answer", "new answer"]

    reply = await adapter.send_prompt("Привет", fast_mode=True)

    assert reply == "new answer"
    assert adapter.fast_mode_calls == 1
    assert env.page.events[1:] == ["box.click", "box.fill:Привет", "send.click"]
    assert env.page.wait_timeouts == [base_module.COLD_START_PROMPT_BOX_WAIT_TIMEOUT_MS]
    assert adapter._auth_marker.exists()
    assert adapter._is_fresh_context is False


async def test_second_prompt_uses_warm_timeout(env: _Env) -> None:
    adapter = _Adapter()
    await adapter.send_prompt("one")
    env.page.reply = "second"

    assert await adapter.send_prompt("two") == "second"
    assert env.page.wait_timeouts[-1] == base_module.PROMPT_BOX_WAIT_TIMEOUT_MS


@pytest.mark.parametrize(("has_button", "enabled"), [(False, True), (True, False)])
async def test_send_prompt_falls_back_to_enter(env: _Env, has_button: bool, enabled: bool) -> None:
    env.page.has_send_button = has_button
    env.page.send_enabled = enabled
    adapter = _Adapter()

    assert await adapter.send_prompt("hi") == "new answer"
    assert "box.press:Enter" in env.page.events
    assert "send.click" not in env.page.events
    assert adapter.fast_mode_calls == 0


async def test_fast_mode_failure_is_swallowed(env: _Env) -> None:
    adapter = _Adapter()
    adapter.fast_mode_error = RuntimeError("toggle not found")

    assert await adapter.send_prompt("hi", fast_mode=True) == "new answer"


async def test_send_prompt_uses_second_prompt_selector(env: _Env) -> None:
    env.page.visible_selectors = {"[contenteditable='true']"}
    adapter = _Adapter()

    assert await adapter.send_prompt("hi") == "new answer"
    assert len(env.page.wait_timeouts) == 2


async def test_no_response_times_out(monkeypatch: pytest.MonkeyPatch, env: _Env) -> None:
    monkeypatch.setattr(base_module, "RESPONSE_WAIT_TIMEOUT_SECONDS", 0.05)
    env.page.produce_reply = False
    adapter = _Adapter()

    with pytest.raises(RuntimeError, match="response to appear"):
        await adapter.send_prompt("hi")
    assert not adapter._auth_marker.exists()


async def test_never_stabilizing_response_times_out(monkeypatch: pytest.MonkeyPatch, env: _Env) -> None:
    monkeypatch.setattr(base_module, "RESPONSE_WAIT_TIMEOUT_SECONDS", 0.05)
    env.page.ever_changing = True
    adapter = _Adapter()

    with pytest.raises(RuntimeError, match="did not stabilize"):
        await adapter.send_prompt("hi")


async def test_is_limit_reached_reads_body_case_insensitively(env: _Env) -> None:
    env.page.body = "You hit the DAILY LIMIT for today"
    adapter = _Adapter()

    assert await adapter.is_limit_reached() is True
    env.page.body = "all good"
    assert await adapter.is_limit_reached() is False


async def test_is_limit_reached_false_when_body_unreadable(env: _Env) -> None:
    env.page.body_error = True

    assert await _Adapter().is_limit_reached() is False


async def test_is_logged_in_false_when_body_unreadable(env: _Env) -> None:
    adapter = _Adapter()
    await adapter.open()
    env.page.body_error = True

    assert await adapter.is_logged_in() is False


async def test_close_stops_everything(env: _Env) -> None:
    adapter = _Adapter()
    await adapter.open()

    await adapter.close()

    assert env.contexts[0].closed is True
    assert env.playwright.stopped is True
    assert adapter._context is None and adapter._playwright is None


async def test_mark_authenticated_ignores_os_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(base_module, "PROFILES_DIR", tmp_path / "missing" / "deeper")
    adapter = _Adapter()

    adapter._mark_authenticated()

    assert not adapter._auth_marker.exists()
