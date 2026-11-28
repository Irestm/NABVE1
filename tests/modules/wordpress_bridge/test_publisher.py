from __future__ import annotations

import sys
import types
from pathlib import Path
from typing import Any

import pytest

from modules.wordpress_bridge import content_processor, wp_draft_publisher
from modules.wordpress_bridge.domain import DraftContent
from modules.wordpress_bridge.wp_draft_publisher import WordPressSession


class _FakeLocatorHandle:
    def __init__(self, page: "_FakePage", selector: str) -> None:
        self._page = page
        self._selector = selector

    async def fill(self, value: str) -> None:
        self._page.calls.append(("fill", self._selector, value))

    async def click(self) -> None:
        self._page.calls.append(("click", self._selector, None))

    async def set_input_files(self, path: str) -> None:
        self._page.calls.append(("set_input_files", self._selector, path))


class _FakeLocator:
    def __init__(self, page: "_FakePage", selector: str) -> None:
        self.first = _FakeLocatorHandle(page, selector)


class _FakePage:
    def __init__(self, *, logged_in: bool = True, login_fails: bool = False) -> None:
        self.calls: list[tuple[str, str, Any]] = []
        self.url: str = "https://blog.example.com/wp-admin/post.php?post=42&action=edit"
        self._logged_in = logged_in
        self._login_fails = login_fails
        self.closed: bool = False

    def is_closed(self) -> bool:
        return self.closed

    async def goto(self, url: str, wait_until: str = "") -> None:
        self.calls.append(("goto", url, wait_until))

    async def wait_for_selector(self, selector: str, timeout: int = 0, state: str = "") -> None:
        self.calls.append(("wait", selector, timeout))
        if selector == wp_draft_publisher._ADMIN_BAR_SELECTOR:
            if timeout == 3_000 and not self._logged_in:
                raise TimeoutError("admin bar not visible")
            if timeout == wp_draft_publisher.LOGIN_WAIT_TIMEOUT_MS and self._login_fails:
                raise TimeoutError("user never logged in")

    def locator(self, selector: str) -> _FakeLocator:
        return _FakeLocator(self, selector)


class _FakeContext:
    def __init__(self, page: _FakePage, *, preexisting: bool = True, close_fails: bool = False) -> None:
        self.pages: list[_FakePage] = [page] if preexisting else []
        self._page = page
        self.new_page_calls: int = 0
        self.closed: bool = False
        self._close_fails = close_fails

    async def new_page(self) -> _FakePage:
        self.new_page_calls += 1
        self.pages.append(self._page)
        return self._page

    async def close(self) -> None:
        self.closed = True
        if self._close_fails:
            raise RuntimeError("context already gone")


class _FakeChromium:
    def __init__(self, context: _FakeContext) -> None:
        self._context = context
        self.launch_kwargs: list[dict[str, Any]] = []

    async def launch_persistent_context(self, **kwargs: Any) -> _FakeContext:
        self.launch_kwargs.append(kwargs)
        return self._context


class _FakePlaywright:
    def __init__(self, context: _FakeContext, *, stop_fails: bool = False) -> None:
        self.chromium = _FakeChromium(context)
        self.stopped: bool = False
        self._stop_fails = stop_fails

    async def stop(self) -> None:
        self.stopped = True
        if self._stop_fails:
            raise RuntimeError("driver already stopped")


class _FakeStarter:
    def __init__(self, playwright: _FakePlaywright) -> None:
        self._playwright = playwright
        self.start_calls: int = 0

    async def start(self) -> _FakePlaywright:
        self.start_calls += 1
        return self._playwright


def _install_fake_playwright(monkeypatch: pytest.MonkeyPatch, playwright: _FakePlaywright) -> _FakeStarter:
    starter = _FakeStarter(playwright)
    package = types.ModuleType("playwright")
    async_api = types.ModuleType("playwright.async_api")
    setattr(async_api, "async_playwright", lambda: starter)
    setattr(package, "async_api", async_api)
    monkeypatch.setitem(sys.modules, "playwright", package)
    monkeypatch.setitem(sys.modules, "playwright.async_api", async_api)
    return starter


@pytest.fixture(autouse=True)
def _profiles_in_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(wp_draft_publisher, "PROFILES_DIR", tmp_path / "profiles")


def _selectors(page: _FakePage, action: str) -> list[str]:
    return [selector for kind, selector, _ in page.calls if kind == action]


async def test_publish_draft_fills_title_body_and_saves_without_publishing(monkeypatch: pytest.MonkeyPatch) -> None:
    page = _FakePage()
    playwright = _FakePlaywright(_FakeContext(page))
    _install_fake_playwright(monkeypatch, playwright)

    content = DraftContent(title="Заголовок", html_body="<p>Тело</p>")
    result = await wp_draft_publisher.publish_draft("https://blog.example.com/", content)

    assert result.title == "Заголовок"
    assert result.edit_url == page.url
    gotos = _selectors(page, "goto")
    assert gotos == [
        "https://blog.example.com/wp-admin/",
        "https://blog.example.com/wp-admin/post-new.php",
    ]
    fills = [(selector, value) for kind, selector, value in page.calls if kind == "fill"]
    assert (wp_draft_publisher._TITLE_SELECTOR, "Заголовок") in fills
    assert (wp_draft_publisher._HTML_TEXTAREA_SELECTOR, "<p>Тело</p>") in fills
    clicks = _selectors(page, "click")
    assert clicks[-1] == wp_draft_publisher._SAVE_DRAFT_SELECTOR
    assert not any("Publish" in selector for selector in clicks)
    assert wp_draft_publisher._FEATURED_IMAGE_PANEL_BUTTON not in clicks
    assert playwright.stopped is True


async def test_publish_draft_launches_visible_persistent_profile(monkeypatch: pytest.MonkeyPatch) -> None:
    page = _FakePage()
    playwright = _FakePlaywright(_FakeContext(page))
    _install_fake_playwright(monkeypatch, playwright)

    session = WordPressSession("https://blog.example.com")
    await session.publish_draft(DraftContent(title="t", html_body="b"))

    kwargs = playwright.chromium.launch_kwargs[0]
    assert kwargs["headless"] is False
    assert kwargs["user_data_dir"] == str(session.profile_dir)
    assert session.profile_dir.is_dir()
    await session.close()


async def test_publish_draft_uploads_featured_image(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    page = _FakePage()
    _install_fake_playwright(monkeypatch, _FakePlaywright(_FakeContext(page)))
    image = tmp_path / "cover.png"
    image.write_bytes(b"png")

    content = DraftContent(
        title="t", html_body="b", image_paths=[str(image)], featured_image_path=str(image)
    )
    await wp_draft_publisher.publish_draft("https://blog.example.com", content)

    uploads = [(selector, value) for kind, selector, value in page.calls if kind == "set_input_files"]
    assert uploads == [(wp_draft_publisher._MEDIA_FILE_INPUT, str(image))]
    clicks = _selectors(page, "click")
    featured_index = clicks.index(wp_draft_publisher._FEATURED_IMAGE_PANEL_BUTTON)
    assert clicks.index(wp_draft_publisher._MEDIA_UPLOAD_TAB) > featured_index
    assert clicks.index(wp_draft_publisher._SAVE_DRAFT_SELECTOR) > featured_index


async def test_not_logged_in_waits_for_manual_login(monkeypatch: pytest.MonkeyPatch) -> None:
    page = _FakePage(logged_in=False)
    _install_fake_playwright(monkeypatch, _FakePlaywright(_FakeContext(page)))

    await wp_draft_publisher.publish_draft("https://blog.example.com", DraftContent(title="t", html_body="b"))

    admin_waits = [
        timeout for kind, selector, timeout in page.calls
        if kind == "wait" and selector == wp_draft_publisher._ADMIN_BAR_SELECTOR
    ]
    assert admin_waits == [3_000, wp_draft_publisher.LOGIN_WAIT_TIMEOUT_MS]


async def test_login_timeout_propagates_and_session_is_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    page = _FakePage(logged_in=False, login_fails=True)
    context = _FakeContext(page)
    playwright = _FakePlaywright(context)
    _install_fake_playwright(monkeypatch, playwright)

    with pytest.raises(TimeoutError):
        await wp_draft_publisher.publish_draft("https://blog.example.com", DraftContent(title="t", html_body="b"))

    assert context.closed is True
    assert playwright.stopped is True
    assert not any("post-new" in url for url in _selectors(page, "goto"))


async def test_missing_playwright_raises_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "playwright", None)
    monkeypatch.setitem(sys.modules, "playwright.async_api", None)

    with pytest.raises(RuntimeError, match="playwright is not installed"):
        await wp_draft_publisher.publish_draft("https://blog.example.com", DraftContent(title="t", html_body="b"))


async def test_ensure_page_creates_new_page_when_context_empty_and_reuses_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = _FakePage()
    context = _FakeContext(page, preexisting=False)
    starter = _install_fake_playwright(monkeypatch, _FakePlaywright(context))

    session = WordPressSession("https://blog.example.com")
    first = await session._ensure_page()
    second = await session._ensure_page()
    assert first is page and second is page
    assert context.new_page_calls == 1
    assert starter.start_calls == 1

    page.closed = True
    await session._ensure_page()
    assert starter.start_calls == 1
    await session.close()


async def test_close_swallows_errors_and_resets_state(monkeypatch: pytest.MonkeyPatch) -> None:
    page = _FakePage()
    context = _FakeContext(page, close_fails=True)
    playwright = _FakePlaywright(context, stop_fails=True)
    _install_fake_playwright(monkeypatch, playwright)

    session = WordPressSession("https://blog.example.com")
    await session._ensure_page()
    await session.close()

    assert context.closed is True
    assert playwright.stopped is True
    assert session._context is None
    assert session._page is None
    assert session._playwright is None
    await session.close()


class _FakePdfPage:
    def __init__(self, text: str | None) -> None:
        self._text = text

    def extract_text(self) -> str | None:
        return self._text


def _install_fake_pypdf(monkeypatch: pytest.MonkeyPatch, texts: list[str | None]) -> None:
    module = types.ModuleType("pypdf")

    class _Reader:
        def __init__(self, path: str) -> None:
            self.pages = [_FakePdfPage(text) for text in texts]

    setattr(module, "PdfReader", _Reader)
    monkeypatch.setitem(sys.modules, "pypdf", module)


def test_pdf_to_html_wraps_non_empty_lines(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _install_fake_pypdf(monkeypatch, ["Первая строка\n\n  Вторая  ", None, "   ", "Третья"])
    source = tmp_path / "doc.pdf"
    source.write_bytes(b"%PDF")

    assert content_processor.pdf_to_html(str(source)) == "<p>Первая строка</p>\n<p>Вторая</p>\n<p>Третья</p>"


@pytest.mark.xfail(
    reason=(
        "BUG: content_processor.pdf_to_html (строка 49) вставляет текст PDF в <p> без html.escape — "
        "'<script>' из пользовательского документа попадает в тело черновика WordPress как разметка"
    ),
    strict=True,
)
def test_pdf_to_html_escapes_user_text(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _install_fake_pypdf(monkeypatch, ["<script>alert(1)</script> & co"])
    source = tmp_path / "doc.pdf"
    source.write_bytes(b"%PDF")

    html = content_processor.pdf_to_html(str(source))

    assert "<script>" not in html
    assert "&lt;script&gt;" in html


@pytest.mark.xfail(
    reason=(
        "BUG: content_processor.build_draft_content (строка 87) подставляет имя файла картинки в "
        "src=\"...\" без экранирования — кавычка в имени ломает атрибут и позволяет внедрить onerror"
    ),
    strict=True,
)
def test_inline_image_name_is_attribute_escaped(tmp_path: Path) -> None:
    first = tmp_path / "cover.png"
    evil = tmp_path / 'x" onerror="alert(1).png'
    content = content_processor.build_draft_content([str(first), str(evil)])

    assert 'onerror="alert(1)' not in content.html_body


async def test_rewrite_html_for_blog_returns_router_text(monkeypatch: pytest.MonkeyPatch) -> None:
    from modules.ai_bridge.providers import router

    prompts: list[str] = []

    class _Answer:
        text = "<h2>Готово</h2>"

    class _Router:
        async def ask(self, prompt: str) -> _Answer:
            prompts.append(prompt)
            return _Answer()

    monkeypatch.setattr(router, "get_router", lambda: _Router())

    assert await content_processor.rewrite_html_for_blog("<p>raw</p>") == "<h2>Готово</h2>"
    assert prompts and prompts[0].endswith("<p>raw</p>")


async def test_rewrite_html_for_blog_falls_back_on_error(monkeypatch: pytest.MonkeyPatch) -> None:
    from modules.ai_bridge.providers import router

    class _Router:
        async def ask(self, prompt: str) -> Any:
            raise RuntimeError("no provider")

    monkeypatch.setattr(router, "get_router", lambda: _Router())

    assert await content_processor.rewrite_html_for_blog("<p>raw</p>") == "<p>raw</p>"
