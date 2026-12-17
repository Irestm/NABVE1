from __future__ import annotations

import asyncio
from collections.abc import Callable

from core.lifecycle.worker import PeriodicWorker
from core.logger import get_logger
from modules.plugin_agent import service_layer
from modules.plugin_agent.uow import PluginAgentUnitOfWork

logger = get_logger(__name__)


class GapPromotionWorker(PeriodicWorker):
    """Periodically turns 'ready_for_generation' candidates into pending
    plugins by delegating to service_layer.process_next_ready_candidate —
    this class only owns the polling thread."""

    def __init__(
        self,
        interval_seconds: int = 300,
        uow_factory: Callable[[], PluginAgentUnitOfWork] = PluginAgentUnitOfWork,
    ) -> None:
        super().__init__("plugin-gap-promotion", interval_seconds)
        self._uow_factory = uow_factory

    def _tick(self) -> None:
        asyncio.run(service_layer.process_next_ready_candidate(self._uow_factory()))
