from __future__ import annotations

import asyncio
from collections.abc import Callable

from core.lifecycle.worker import PeriodicWorker
from core.logger import get_logger
from core.message_bus import MessageBus, message_bus
from modules.calendar import service_layer
from modules.calendar.uow import CalendarUnitOfWork

logger = get_logger(__name__)


class ReminderChecker(PeriodicWorker):
    """Background poller: every `interval_seconds`, asks the calendar
    service layer which reminders are due and lets it publish ReminderDue
    to the message bus. This class only owns the thread/scheduling — actual
    notification delivery lives in subscribers (desktop notification,
    optionally spoken reminder), so this file no longer needs to know how a
    reminder is presented to the user."""

    def __init__(
        self,
        interval_seconds: int = 30,
        uow_factory: Callable[[], CalendarUnitOfWork] = CalendarUnitOfWork,
        bus: MessageBus = message_bus,
    ) -> None:
        super().__init__("calendar-reminder-checker", interval_seconds)
        self._uow_factory = uow_factory
        self._bus = bus

    def _tick(self) -> None:
        handled = asyncio.run(service_layer.check_due_reminders(self._uow_factory(), self._bus))
        if handled:
            logger.info("Handled %d due reminder(s)", handled)
