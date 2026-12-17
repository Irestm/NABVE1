from __future__ import annotations

from datetime import datetime
from typing import Any

from core.i18n import Message, t
from modules.plugin_agent.plugin_interface import PluginBase

_NOW = Message("Сейчас {time}, {date}.", "Зараз {time}, {date}.", "It is {time}, {date}.")


class CurrentTimePlugin(PluginBase):
    name = "plugin_current_time"
    description = "Reports the current local date and time."
    trigger_patterns = [
        "который час",
        "какое сегодня число",
        "what time is it",
        "what's the date today",
    ]

    def execute(self, params: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now()
        return {
            "iso": now.isoformat(),
            "human": now.strftime("%Y-%m-%d %H:%M:%S"),
            "message": t(_NOW, time=now.strftime("%H:%M"), date=now.strftime("%d.%m.%Y")),
        }


plugin = CurrentTimePlugin()
