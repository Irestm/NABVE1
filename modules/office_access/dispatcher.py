"""Entry point for Jarvis <-> LibreOffice Base voice control.

process_access_command(text) is the module's whole public surface for
actually running a command: ensure the shared office bridge process is up ->
parse -> send -> speak the result. register_commands(dispatcher) wires
exactly one command ("access_command", a raw-text param) into the shared
dispatcher — same reasoning as modules/office_writer/dispatcher.py's
register_commands docstring.
"""

from __future__ import annotations

from typing import Any

from core import system_messages
from core.dispatcher import CommandDispatcher
from core.i18n import plural, t
from core.logger import get_logger
from modules.office_access import command_parser
from modules.office_access import messages as msg
from modules.office_access.bridge_client import OfficeAccessUnavailableError, office_access_bridge_client

logger = get_logger(__name__)


def _format_rows(data: dict[str, Any]) -> str:
    rows = data.get("rows") or []
    if not rows:
        return t(msg.NO_ROWS)
    columns = data.get("columns") or []
    lines = []
    for index, row in enumerate(rows, start=1):
        pairs = ", ".join(f"{column}: {row.get(column, '')}" for column in columns)
        lines.append(f"{index}. {pairs}")
    return " ".join([t(msg.ROWS_FOUND, count=len(rows), records=plural(msg.RECORDS, len(rows))), *lines])


def _success_message(action: str, params: dict[str, Any], data: dict[str, Any]) -> str:
    if action == "open_database":
        return t(msg.DATABASE_OPENED, name=data.get("opened", "")).strip()
    if action == "create_table":
        return t(msg.TABLE_CREATED, name=params.get("name", "")).strip()
    if action == "delete_table":
        return t(msg.TABLE_DELETED, name=params.get("name", "")).strip()
    if action == "list_tables":
        tables = data.get("tables") or []
        return t(msg.TABLES, tables=", ".join(tables)) if tables else t(msg.NO_TABLES)
    if action == "list_rows":
        return _format_rows(data)
    return t(msg.REPLIES.get(action, system_messages.DONE))


async def process_access_command(text: str) -> str:
    """1. parse `text` (rule-based, then AI structuring as a fallback);
    2. make sure the shared office bridge process is up, launching it if
    needed; 3. send the command; 4. return a short Russian sentence for TTS
    describing what happened. Never raises."""
    parsed = await command_parser.parse_command(text)
    if parsed is None:
        return t(msg.NOT_UNDERSTOOD)

    try:
        await office_access_bridge_client.ensure_bridge_running()
        response = await office_access_bridge_client.send_command(parsed.action, parsed.params)
    except OfficeAccessUnavailableError as exc:
        logger.warning("Office Access command '%s' failed: %s", parsed.action, exc)
        return t(msg.UNAVAILABLE)

    if response.get("status") != "success":
        message = response.get("message") or t(system_messages.UNKNOWN_ERROR)
        logger.info("Office Access rejected command '%s': %s", parsed.action, message)
        return message

    data = response.get("data") or {}
    return _success_message(parsed.action, parsed.params, data)


async def _handle_access_command(params: dict[str, Any]) -> dict[str, Any]:
    text = params.get("text")
    if not text:
        raise ValueError("Missing required parameter 'text'")
    message = await process_access_command(text)
    return {"message": message}


def register_commands(dispatcher: CommandDispatcher) -> None:
    dispatcher.register(
        "access_command",
        _handle_access_command,
        dangerous=False,
        description=(
            "Управление базой данных LibreOffice Base голосом (аналог Access — свой формат .odb с "
            "встроенной HSQLDB, файлы Microsoft Access .accdb/.mdb не поддерживаются): открытие/"
            "сохранение/закрытие базы, создание и удаление таблиц, добавление/изменение/удаление записей, "
            "просмотр записей и списка таблиц. Использовать при любом упоминании Access, базы данных, "
            "таблиц с записями (не путать с таблицами Word/Excel) (text — полная исходная фраза "
            "пользователя)."
        ),
    )
