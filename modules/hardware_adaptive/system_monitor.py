from __future__ import annotations

import asyncio
import time

import psutil

from core.config import BASE_DIR
from core.i18n import announcement_language, t
from core.lifecycle.worker import PeriodicWorker
from core.logger import get_logger
from core.message_bus import MessageBus, message_bus
from modules.hardware_adaptive import messages as msg
from modules.hardware_adaptive.events import HardwareAlertRaised

logger = get_logger(__name__)

_BATTERY_LOW_PERCENT = 15
_DISK_LOW_FREE_PERCENT = 10
_ALERT_COOLDOWN_SECONDS = 30 * 60


class HardwareMonitor(PeriodicWorker):
    """Background poller: every `interval_seconds`, checks a few local,
    zero-cost system metrics via psutil (no network, no paid service) and
    publishes HardwareAlertRaised when a threshold is crossed, gated by a
    per-metric cooldown. Mirrors modules.calendar.notifier.ReminderChecker's
    shape — this class only owns thread/scheduling/threshold logic; actual
    delivery is a message-bus subscriber (see
    core.voice.proactive_announcer.ProactiveAnnouncer)."""

    def __init__(self, interval_seconds: int = 60, bus: MessageBus = message_bus) -> None:
        super().__init__("hardware-monitor", interval_seconds)
        self._bus = bus
        self._last_alert_at: dict[str, float] = {}

    def _tick(self) -> None:
        asyncio.run(self._check_once_async())

    async def _check_once_async(self) -> None:
        await self._check_battery()
        await self._check_disk()

    def _should_alert(self, metric: str) -> bool:
        last = self._last_alert_at.get(metric)
        return last is None or (time.monotonic() - last) >= _ALERT_COOLDOWN_SECONDS

    async def _publish(self, metric: str, severity: str, message: str, value: float) -> None:
        self._last_alert_at[metric] = time.monotonic()
        await self._bus.publish(HardwareAlertRaised(metric=metric, severity=severity, message=message, value=value))

    async def _check_battery(self) -> None:
        battery = psutil.sensors_battery()
        if battery is None or battery.power_plugged:
            return
        if battery.percent >= _BATTERY_LOW_PERCENT or not self._should_alert("battery"):
            return
        await self._publish(
            "battery",
            "warning",
            t(msg.BATTERY_LOW, announcement_language(), percent=round(battery.percent)),
            battery.percent,
        )

    async def _check_disk(self) -> None:
        usage = psutil.disk_usage(str(BASE_DIR))
        free_percent = 100 - usage.percent
        if free_percent >= _DISK_LOW_FREE_PERCENT or not self._should_alert("disk"):
            return
        await self._publish(
            "disk",
            "warning",
            t(msg.DISK_LOW, announcement_language(), percent=round(free_percent)),
            free_percent,
        )
