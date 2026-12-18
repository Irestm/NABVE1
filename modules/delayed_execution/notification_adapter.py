from __future__ import annotations

import asyncio

from core.i18n import announcement_language, t
from core.logger import get_logger
from modules.calendar.notification_adapter import notify
from modules.delayed_execution import messages as msg
from modules.delayed_execution.events import DelayedCommandFinished

logger = get_logger(__name__)


async def send_desktop_notification(event: DelayedCommandFinished) -> None:
    try:
        await asyncio.to_thread(notify, t(msg.NOTIFICATION_TITLE, announcement_language()), event.message)
    except Exception:
        logger.exception("Failed to show desktop notification for delayed command id=%s", event.task_id)
