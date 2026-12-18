from __future__ import annotations

from core.i18n import reply_language, supported, t
from core.logger import get_logger
from core.models import GENERIC_EXECUTED_MESSAGE, CommandResponse, CommandStatus
from core.system_messages import CONFIRMATION_QUESTIONS, CONFIRMATION_REQUIRED
from core.voice import gender as gender_module
from core.voice import messages as msg

logger = get_logger(__name__)


def localize_response(response: CommandResponse, language: str) -> str:
    if response.status == CommandStatus.EXECUTED and response.message != GENERIC_EXECUTED_MESSAGE:
        return response.message
    if (
        response.status == CommandStatus.CONFIRMATION_REQUIRED
        and response.message not in ("", t(CONFIRMATION_REQUIRED))
        and reply_language() == supported(language)
    ):
        return response.message
    if response.status == CommandStatus.FAILED and response.explained and reply_language() == supported(language):
        return response.message
    question = CONFIRMATION_QUESTIONS.get(response.command)
    if response.status == CommandStatus.CONFIRMATION_REQUIRED and question is not None:
        return t(question, language)
    return t(msg.STATUS_REPLIES[response.status], language)


def not_understood(language: str) -> str:
    logger.info("Speaking the not-understood fallback (language=%s)", language)
    return gender_module.pick(t(msg.NOT_UNDERSTOOD_MALE, language), t(msg.NOT_UNDERSTOOD_FEMALE, language))


def tray_hide_ack(language: str) -> str:
    return t(msg.TRAY_HIDE, language)


def tray_show_ack(language: str) -> str:
    return t(msg.TRAY_SHOW, language)
