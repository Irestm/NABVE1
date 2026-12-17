"""Entry point for Jarvis <-> LibreOffice Writer voice control.

process_word_command(text) is the module's whole public surface for
actually running a command: ensure the bridge process is up -> parse ->
send -> speak the result. register_commands(dispatcher) wires exactly one
command ("word_command", a raw-text param) into the shared dispatcher, same
reasoning as modules/blender_control/dispatcher.py's register_commands
docstring — one generic command lets the global AI intent_classifier route
any Writer-flavored utterance here with a single candidate, and this
module's own command_parser.py turns the raw text into a specific action.
"""

from __future__ import annotations

from typing import Any

from core import system_messages
from core.dispatcher import CommandDispatcher
from core.i18n import t
from core.logger import get_logger
from modules.office_writer import command_parser
from modules.office_writer import messages as msg
from modules.office_writer.bridge_client import OfficeWriterUnavailableError, office_writer_bridge_client

logger = get_logger(__name__)


def _format_headings(data: dict[str, Any]) -> str:
    headings = data.get("headings") or []
    if not headings:
        return t(msg.NO_HEADINGS)
    lines = [f"{'  ' * (heading['level'] - 1)}{heading['text']}" for heading in headings]
    return t(msg.OUTLINE, headings="; ".join(lines))


def _success_message(action: str, params: dict[str, Any], data: dict[str, Any]) -> str:
    if action == "open_document":
        return t(system_messages.OPENED, name=data.get("opened") or t(msg.DOCUMENT))
    if action == "list_headings":
        return _format_headings(data)
    return t(msg.REPLIES.get(action, system_messages.DONE))


async def process_word_command(text: str) -> str:
    """1. parse `text` (rule-based, then AI structuring as a fallback);
    2. make sure the bridge process is up, launching it if needed; 3. send
    the command (its own "open_document" handler launches soffice itself
    if it isn't running yet); 4. return a short Russian sentence for TTS
    describing what happened. Never raises."""
    parsed = await command_parser.parse_command(text)
    if parsed is None:
        return t(msg.NOT_UNDERSTOOD)

    try:
        await office_writer_bridge_client.ensure_bridge_running()
        response = await office_writer_bridge_client.send_command(parsed.action, parsed.params)
    except OfficeWriterUnavailableError as exc:
        logger.warning("Office Writer command '%s' failed: %s", parsed.action, exc)
        return t(msg.UNAVAILABLE)

    if response.get("status") != "success":
        message = response.get("message") or t(system_messages.UNKNOWN_ERROR)
        logger.info("Office Writer rejected command '%s': %s", parsed.action, message)
        return message

    data = response.get("data") or {}
    return _success_message(parsed.action, parsed.params, data)


async def _handle_word_command(params: dict[str, Any]) -> dict[str, Any]:
    text = params.get("text")
    if not text:
        raise ValueError("Missing required parameter 'text'")
    message = await process_word_command(text)
    return {"message": message}


def register_commands(dispatcher: CommandDispatcher) -> None:
    dispatcher.register(
        "word_command",
        _handle_word_command,
        dangerous=False,
        description=(
            "Управление текстовым редактором LibreOffice Writer голосом: открытие/сохранение/закрытие "
            "документа, вставка и замена текста, форматирование (жирный, курсив, подчёркивание, размер и "
            "цвет шрифта, выравнивание), заголовки, маркированные и нумерованные списки, таблицы (вставка, "
            "добавление и удаление строк/столбцов), разрыв страницы, отмена и повтор действия. "
            "Использовать при любом упоминании Word, Writer, LibreOffice или работы с текстовым документом "
            "(text — полная исходная фраза пользователя)."
        ),
    )
