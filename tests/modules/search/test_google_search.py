from __future__ import annotations

import sys
import types
from dataclasses import dataclass, field
from typing import Any

import pytest

from modules.search import google
from modules.search.google import GoogleSearchAdapter


@dataclass
class _Result:
    title: str
    href: str | None
    container_text: str | None = None
    title_fails: bool = False


@dataclass
class _State:
    results: list[_Result] = field(default_factory=list)
    consent_present: bool = False
    results_missing: bool = False
    goto_urls: list[str] = field(default_factory=list)
    consent_clicks: int = 0
    browser_closed: bool = False
    playwright_stopped: bool = False
    launch_kwargs: list[dict[str, Any]] = field(default_factory=list)


class _ContainerLocator:
    def __init__(self, result: _Result) -> None:
        self._result = result

    async def inner_text(self) -> str:
        if self._result.container_text is None:
            raise RuntimeError("no snippet container")
        return self._result.container_text


class _LinkLocator:
    def __init__(self, result: _Result) -> None:
        self._result = result

    async def get_attribute(self, name: str) -> str | None:
        assert name == "href"
        return self._result.href


class _HeaderLocator:
    def __init__(self, result: _Result) -> None:
        self._result = result

    async def inner_text(self) -> str:
        if self._result.title_fails:
            raise RuntimeError("detached")
        return self._result.title

    def locator(self, selector: str) -> Any:
        if selector.startswith("xpath=ancestor::a"):
            return _LinkLocator(self._result)
        return _ContainerLocator(self._result)


class _HeadersLocator:
    def __init__(self, state: _State) -> None:
        self._state = state

    async def count(self) -> int:
        return len(self._state.results)

    def nth(self, index: int) -> _HeaderLocator:
        return _HeaderLocator(self._state.results[index])


class _ConsentButton:
    def __init__(self, state: _State) -> None:
        self._state = state

    async def click(self, timeout: int = 0) -> None:
        if not self._state.consent_present:
            raise TimeoutError("no consent dialog")
        self._state.consent_clicks += 1


class _Page:
    def __init__(self, state: _State) -> None:
        self._state = state

    async def goto(self, url: str, wait_until: str = "") -> None:
        self._state.goto_urls.append(url)

    def get_by_role(self, role: str, name: Any = None) -> _ConsentButton:
        return _ConsentButton(self._state)

    async def wait_for_selector(self, selector: str, timeout: int = 0) -> None:
        if self._state.results_missing:
            raise TimeoutError("no results")

    def locator(self, selector: str) -> _HeadersLocator:
        return _HeadersLocator(self._state)


class _Browser:
    def __init__(self, state: _State) -> None:
        self._state = state

    async def new_page(self) -> _Page:
        return _Page(self._state)

    async def close(self) -> None:
        self._state.browser_closed = True


class _Chromium:
    def __init__(self, state: _State) -> None:
        self._state = state

    async def launch(self, **kwargs: Any) -> _Browser:
        self._state.launch_kwargs.append(kwargs)
        return _Browser(self._state)


class _Playwright:
    def __init__(self, state: _State) -> None:
        self._state = state
        self.chromium = _Chromium(state)

    async def stop(self) -> None:
        self._state.playwright_stopped = True


class _Starter:
    def __init__(self, state: _State) -> None:
        self._state = state

    async def start(self) -> _Playwright:
        return _Playwright(self._state)


def _install(monkeypatch: pytest.MonkeyPatch, state: _State) -> None:
    package = types.ModuleType("playwright")
    async_api = types.ModuleType("playwright.async_api")
    setattr(async_api, "async_playwright", lambda: _Starter(state))
    setattr(package, "async_api", async_api)
    monkeypatch.setitem(sys.modules, "playwright", package)
    monkeypatch.setitem(sys.modules, "playwright.async_api", async_api)


async def test_search_builds_encoded_url_and_parses_results(monkeypatch: pytest.MonkeyPatch) -> None:
    state = _State(
        results=[
            _Result("Python ", "https://python.org", "Python \nOfficial\nsite"),
            _Result("Docs", "https://docs.python.org", "Docs reference"),
        ]
    )
    _install(monkeypatch, state)

    results = await google.search("погода & новости", num_results=3)

    assert state.goto_urls == [
        "https://www.google.com/search?q="
        "%D0%BF%D0%BE%D0%B3%D0%BE%D0%B4%D0%B0+%26+%D0%BD%D0%BE%D0%B2%D0%BE%D1%81%D1%82%D0%B8&hl=en"
    ]
    assert state.launch_kwargs == [{"headless": True}]
    assert results == [
        {"title": "Python", "url": "https://python.org", "snippet": "Official site"},
        {"title": "Docs", "url": "https://docs.python.org", "snippet": "reference"},
    ]
    assert state.browser_closed and state.playwright_stopped


async def test_search_respects_num_results(monkeypatch: pytest.MonkeyPatch) -> None:
    state = _State(results=[_Result(f"T{i}", f"https://e{i}.example", "") for i in range(5)])
    _install(monkeypatch, state)

    results = await google.search("q", num_results=2)

    assert [result["title"] for result in results] == ["T0", "T1"]


async def test_search_dismisses_consent_dialog(monkeypatch: pytest.MonkeyPatch) -> None:
    state = _State(consent_present=True, results=[_Result("A", "https://a.example", "A")])
    _install(monkeypatch, state)

    await google.search("q")

    assert state.consent_clicks == 1


async def test_search_skips_entries_without_href_or_broken(monkeypatch: pytest.MonkeyPatch) -> None:
    state = _State(
        results=[
            _Result("NoLink", None, "x"),
            _Result("Broken", "https://b.example", "x", title_fails=True),
            _Result("NoSnippet", "https://c.example", None),
        ]
    )
    _install(monkeypatch, state)

    results = await google.search("q", num_results=5)

    assert results == [{"title": "NoSnippet", "url": "https://c.example", "snippet": ""}]


async def test_search_returns_empty_and_closes_browser_when_no_results(monkeypatch: pytest.MonkeyPatch) -> None:
    state = _State(results_missing=True)
    _install(monkeypatch, state)

    assert await google.search("q") == []
    assert state.browser_closed and state.playwright_stopped


async def test_adapter_exposes_search(monkeypatch: pytest.MonkeyPatch) -> None:
    state = _State(results=[_Result("A", "https://a.example", "A body")])
    _install(monkeypatch, state)

    results = await GoogleSearchAdapter().search("q", 1)

    assert results == [{"title": "A", "url": "https://a.example", "snippet": "body"}]
