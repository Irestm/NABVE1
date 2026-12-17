from __future__ import annotations

from typing import Any

from core.dispatcher import CommandDispatcher
from core.i18n import t
from modules.messaging import messages as msg
from modules.messaging import service_layer
from modules.messaging.uow import MessagingUnitOfWork


def _looks_like_telegram_identifier(identifier: str) -> bool:
    """A real Telegram @username or phone number is always plain ASCII with
    no spaces — a spoken "следи за Ирой" that never got resolved to an
    actual @username produces an identifier that can NEVER match
    modules/telegram/watcher.py's `sender_identifier` (a real username, or
    the numeric user id for a contact with none), since that comparison is
    deliberately literal (see service_layer._normalize_identifier). Without
    this check, watching such a contact used to silently accept it and then
    just never fire, with nothing telling the user why. Deliberately loose
    (no length/charset check beyond this) so it doesn't reject anything a
    real username or phone number could actually look like."""
    return identifier.isascii() and " " not in identifier


async def _handle_watch_contact(params: dict[str, Any]) -> dict[str, Any]:
    identifier = params.get("identifier")
    if not identifier:
        raise ValueError("Не указан идентификатор контакта.")
    source = params.get("source") or "telegram"
    if source == "telegram" and not _looks_like_telegram_identifier(identifier):
        raise ValueError(
            f"«{identifier}» не похоже на телеграм-username или номер телефона. Назовите точный "
            "@username контакта — отслеживание по одному только имени пока не поддерживается."
        )
    note = params.get("note", "")
    contact_id = service_layer.add_watched_contact(MessagingUnitOfWork(), source, identifier, note)
    return {
        "id": contact_id,
        "identifier": identifier,
        "message": t(msg.WATCHING, contact=identifier),
    }


async def _handle_list_watched(_params: dict[str, Any]) -> dict[str, Any]:
    contacts = service_layer.list_watched_contacts(MessagingUnitOfWork())
    if contacts:
        listed = "; ".join(contact.identifier for contact in contacts)
        message = t(msg.WATCHED, contacts=listed)
    else:
        message = t(msg.NOBODY_WATCHED)
    return {
        "contacts": [{"id": c.id, "source": c.source, "identifier": c.identifier, "note": c.note} for c in contacts],
        "message": message,
    }


async def _handle_reply(params: dict[str, Any]) -> dict[str, Any]:
    """Dumb executor — by the time this runs, `message_id`/`text` are
    already resolved (which pending message, the punctuation-cleaned
    dictated text) and already confirmed by the user, via
    core/voice/flows/messaging.py's reply. Registered
    dangerous=True (see the module's design notes) specifically so a
    direct /api/command call — which never goes through that resolver —
    still can't send a real message with zero confirmation."""
    message_id = params.get("message_id")
    text = params.get("text")
    if message_id is None:
        raise ValueError("Не указан идентификатор сообщения.")
    if not text:
        raise ValueError("Не указан текст.")

    pending = service_layer.get_message(MessagingUnitOfWork(), int(message_id))
    if pending is None:
        raise ValueError(f"Нет ожидающего сообщения с id {message_id}.")
    if pending.source != "telegram":
        raise ValueError(f"Ответ пока не поддерживается для источника '{pending.source}'.")
    pending_id = pending.id
    if pending_id is None:
        raise RuntimeError(f"Сообщение {message_id} загружено из базы без id.")

    service_layer.queue_outbound_message(MessagingUnitOfWork(), pending.source, pending.sender_identifier, text)

    expected_received_at = params.get("expected_received_at")
    if expected_received_at is None:
        service_layer.mark_replied(MessagingUnitOfWork(), pending_id)
    else:
        current = service_layer.get_message(MessagingUnitOfWork(), pending_id)
        unchanged = (
            current is not None
            and current.received_at is not None
            and current.received_at.isoformat() == expected_received_at
        )
        if unchanged:
            service_layer.mark_replied(MessagingUnitOfWork(), pending_id)
    return {"message_id": pending_id, "message": t(msg.SENT)}


async def _handle_snooze(params: dict[str, Any]) -> dict[str, Any]:
    message_id = params.get("message_id")
    minutes = params.get("minutes")
    if message_id is None:
        raise ValueError("Не указан идентификатор сообщения.")
    if minutes is None:
        raise ValueError("Не указано количество минут.")

    minutes = int(minutes)
    ok = service_layer.snooze(MessagingUnitOfWork(), int(message_id), minutes)
    if not ok:
        raise ValueError(f"Нет ожидающего сообщения с id {message_id}.")
    return {
        "message_id": int(message_id),
        "minutes": minutes,
        "message": t(msg.SNOOZED, minutes=minutes),
    }


def register_commands(dispatcher: CommandDispatcher) -> None:
    dispatcher.register(
        "messaging_watch_contact",
        _handle_watch_contact,
        dangerous=False,
        description=(
            "Начать отслеживать контакт на входящие сообщения по устной формулировке, кого именно "
            "(raw_text) — например «следи за @ira в телеграме». Сам обработчик ожидает identifier "
            "(точный @username/номер), source (по умолчанию 'telegram'), опционально note."
        ),
    )
    dispatcher.register(
        "messaging_list_watched",
        _handle_list_watched,
        dangerous=False,
        description="Показать список отслеживаемых сейчас контактов.",
    )
    dispatcher.register(
        "messaging_reply",
        _handle_reply,
        dangerous=True,
        description=(
            "Ответить на ожидающее сообщение от отслеживаемого контакта, опционально назвав кого "
            "(raw_target) — например «ответь Ире». Сам обработчик ожидает message_id и уже "
            "продиктованный текст; требует подтверждения."
        ),
    )
    dispatcher.register(
        "messaging_snooze",
        _handle_snooze,
        dangerous=False,
        description=(
            "Отложить ожидающее сообщение от отслеживаемого контакта на потом, по устному описанию "
            "(raw_text) — например «отложи Иру на 10 минут». Сам обработчик ожидает message_id и minutes."
        ),
    )
