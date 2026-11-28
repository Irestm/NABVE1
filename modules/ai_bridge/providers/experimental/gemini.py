from __future__ import annotations

import re
from typing import Any

from modules.ai_bridge.providers.experimental.base import BrowserProviderAdapter


class GeminiAdapter(BrowserProviderAdapter):
    name = "gemini"
    url = "https://gemini.google.com/app"
    profile_dirname = "gemini"

    prompt_box_selectors = (
        "div[role='textbox']",
        "[contenteditable='true']",
    )
    response_block_selectors = (
        "message-content",
        ".model-response-text",
        ".markdown",
        "[data-message-author-role='model']",
    )
    limit_markers = (
        "you've reached your daily limit",
        "you've reached your limit",
        "try again later",
        "temporarily unable to respond",
    )

    def _describe(self) -> str:
        return "Gemini (gemini.google.com)"

    async def _ensure_fast_mode(self, page: Any) -> None:
        picker = page.get_by_role("button", name=re.compile("flash", re.I))
        if await picker.count() > 0:
            await picker.first.click()
