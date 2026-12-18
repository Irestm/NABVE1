from __future__ import annotations

import asyncio
from collections.abc import Callable

from core.dispatcher import CommandDispatcher
from core.lifecycle.worker import PeriodicWorker
from core.logger import get_logger
from core.message_bus import MessageBus, message_bus
from modules.delayed_execution import service_layer
from modules.delayed_execution.uow import DelayedExecutionUnitOfWork

logger = get_logger(__name__)


class DelayedCommandRunner(PeriodicWorker):
    """Background poller — every `interval_seconds`, asks the service layer
    to fire any delayed command whose time has come. Same thread/scheduling-
    only shape as modules/calendar/notifier.py's ReminderChecker; the actual
    dispatch lives in service_layer.run_due."""

    def __init__(
        self,
        dispatcher: CommandDispatcher,
        interval_seconds: int = 5,
        uow_factory: Callable[[], DelayedExecutionUnitOfWork] = DelayedExecutionUnitOfWork,
        bus: MessageBus = message_bus,
    ) -> None:
        self._dispatcher = dispatcher
        super().__init__("delayed-command-runner", interval_seconds)
        self._uow_factory = uow_factory
        self._bus = bus

    def _tick(self) -> None:
        handled = asyncio.run(service_layer.run_due(self._uow_factory(), self._dispatcher, bus=self._bus))
        if handled:
            logger.info("Fired %d delayed command(s)", handled)
