from __future__ import annotations

import asyncio

from core.logger import get_logger
from modules.messaging import service_layer as messaging_service_layer
from modules.messaging.domain import OutboundMessage
from modules.messaging.uow import MessagingUnitOfWork
from modules.telegram_userbot import client_manager

logger = get_logger(__name__)

_POLL_INTERVAL_SECONDS = 5.0


async def _send_one(message: OutboundMessage) -> None:
    assert message.id is not None
    for account_id in client_manager.connected_account_ids():
        delivered = await client_manager.send_message(account_id, message.recipient_identifier, message.text)
        if delivered:
            await asyncio.to_thread(
                messaging_service_layer.mark_outbound_delivered, MessagingUnitOfWork(), message.id, True
            )
            return
    await asyncio.to_thread(messaging_service_layer.mark_outbound_delivered, MessagingUnitOfWork(), message.id, False)


class TelegramOutboundPoller:
    """Runs as a task on the application event loop, where the Telegram
    clients live. start() must be called from that loop, after the stored
    accounts are connected: a message sent with no connected account is
    marked undelivered. stop() may be called from any thread."""

    def __init__(self, interval_seconds: float = _POLL_INTERVAL_SECONDS) -> None:
        self._interval_seconds = interval_seconds
        self._loop: asyncio.AbstractEventLoop | None = None
        self._task: asyncio.Task[None] | None = None
        self._last_error: str | None = None

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    @property
    def last_error(self) -> str | None:
        return self._last_error

    def start(self) -> None:
        if self.is_running:
            return
        self._last_error = None
        self._loop = asyncio.get_running_loop()
        self._task = self._loop.create_task(self._run(), name="telegram-outbound-poller")

    def stop(self) -> None:
        loop, task = self._loop, self._task
        self._loop = self._task = None
        if loop is not None and task is not None and not loop.is_closed():
            loop.call_soon_threadsafe(task.cancel)

    async def _run(self) -> None:
        while True:
            try:
                await self._send_pending()
            except Exception as error:
                self._last_error = type(error).__name__
                logger.exception("Telegram outbound poller iteration failed")
            else:
                self._last_error = None
            await asyncio.sleep(self._interval_seconds)

    async def _send_pending(self) -> None:
        pending = await asyncio.to_thread(messaging_service_layer.list_pending_outbound, MessagingUnitOfWork())
        for message in pending:
            if message.source == client_manager.SOURCE:
                await _send_one(message)
