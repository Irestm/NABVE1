from __future__ import annotations

import asyncio
from collections.abc import Callable

from core.lifecycle.worker import PeriodicWorker
from core.logger import get_logger
from core.message_bus import MessageBus, message_bus
from modules.messaging import service_layer
from modules.messaging.uow import MessagingUnitOfWork

logger = get_logger(__name__)


class SnoozeChecker(PeriodicWorker):
    """Background poller: every `interval_seconds`, asks the messaging
    service layer which snoozed messages have elapsed and lets it publish
    MessageReceived to re-surface them — mirrors
    modules.calendar.notifier.ReminderChecker exactly."""

    def __init__(
        self,
        interval_seconds: int = 30,
        uow_factory: Callable[[], MessagingUnitOfWork] = MessagingUnitOfWork,
        bus: MessageBus = message_bus,
    ) -> None:
        super().__init__("messaging-snooze-checker", interval_seconds)
        self._uow_factory = uow_factory
        self._bus = bus

    def _tick(self) -> None:
        handled = asyncio.run(service_layer.check_due_snoozes(self._uow_factory(), self._bus))
        if handled:
            logger.info("Re-surfaced %d snoozed message(s)", handled)
