from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException

from core.message_bus import message_bus
from core.models import (
    MessagingIncomingRequest,
    MessagingIncomingResponse,
    MessagingOutboundAckRequest,
    MessagingOutboundItem,
    PendingMessageResponse,
)
from modules.messaging import service_layer as messaging_service_layer
from modules.messaging.uow import MessagingUnitOfWork

router = APIRouter()


@router.get("/api/messaging/pending", response_model=list[PendingMessageResponse])
async def list_pending_messages() -> list[PendingMessageResponse]:
    """Frontend-facing (unlike /api/messaging/incoming and
    /api/messaging/outbound/*, which are the external-bridge contract from
    modules/messaging/BRIDGE.md) — polled by the Settings UI's pending-
    messages toast."""
    pending = await asyncio.to_thread(messaging_service_layer.list_pending, MessagingUnitOfWork())
    return [
        PendingMessageResponse(
            id=m.id,
            source=m.source,
            sender_label=m.sender_label,
            text=m.text,
            received_at=m.received_at.isoformat() if m.received_at else "",
        )
        for m in pending
        if m.id is not None
    ]


@router.post("/api/messaging/incoming", response_model=MessagingIncomingResponse)
async def receive_messaging_incoming(request: MessagingIncomingRequest) -> MessagingIncomingResponse:
    """Called by an external delivery process (e.g. a separate Telegram bot
    project — see modules/messaging/BRIDGE.md) to hand off one inbound
    message. NABVE1 has no client of its own for any messaging source; this
    is the only way a message ever enters modules.messaging."""
    pending = await asyncio.to_thread(
        messaging_service_layer.record_incoming_message,
        MessagingUnitOfWork(),
        request.source,
        request.sender_identifier,
        request.sender_label,
        request.text,
    )
    if pending is None:
        return MessagingIncomingResponse(recorded=False)
    await messaging_service_layer.notify_new_message(message_bus, pending)
    assert pending.id is not None
    return MessagingIncomingResponse(recorded=True, message_id=pending.id)


@router.get("/api/messaging/outbound/pending", response_model=list[MessagingOutboundItem])
async def list_messaging_outbound_pending() -> list[MessagingOutboundItem]:
    """Polled by the external delivery process to find replies waiting to
    be sent — see modules/messaging/BRIDGE.md."""
    pending = await asyncio.to_thread(messaging_service_layer.list_pending_outbound, MessagingUnitOfWork())
    return [
        MessagingOutboundItem(
            id=item.id,  # type: ignore[arg-type]
            source=item.source,
            recipient_identifier=item.recipient_identifier,
            text=item.text,
            created_at=item.created_at.isoformat(),  # type: ignore[union-attr]
        )
        for item in pending
    ]


@router.post("/api/messaging/outbound/{message_id}/ack")
async def ack_messaging_outbound(message_id: int, request: MessagingOutboundAckRequest) -> dict[str, bool]:
    """Called by the external delivery process once it has attempted to
    send a queued reply — see modules/messaging/BRIDGE.md."""
    if request.status not in ("sent", "failed"):
        raise HTTPException(status_code=400, detail="status must be 'sent' or 'failed'")
    ok = await asyncio.to_thread(
        messaging_service_layer.mark_outbound_delivered,
        MessagingUnitOfWork(),
        message_id,
        request.status == "sent",
    )
    if not ok:
        raise HTTPException(status_code=404, detail="Outbound message not found")
    return {"ok": True}
