from __future__ import annotations

import asyncio

from fastapi import APIRouter

from core.api.deps import VoiceLoopDep
from core.models import CommandResponse, CommandStatus, ConversationTurnResponse
from modules.conversation_log import conversation_log

router = APIRouter()


@router.get("/api/conversation", response_model=list[ConversationTurnResponse])
async def get_conversation(limit: int = 200) -> list[ConversationTurnResponse]:
    """Merged transcript of spoken and typed turns (see
    modules/conversation_log) so the desktop text-chat panel can show — and
    keep across restarts — what the assistant said out loud during a voice
    conversation, not just what was typed."""
    turns = await asyncio.to_thread(conversation_log.recent, max(1, min(limit, 1000)))
    return [ConversationTurnResponse(**turn.to_dict()) for turn in turns]


@router.post("/api/conversation/clear", response_model=CommandResponse)
async def clear_conversation(voice_loop: VoiceLoopDep) -> CommandResponse:
    """Wipes the current session's transcript and the voice loop's one-line
    short-term memory (the "Контекст" button)."""
    await asyncio.to_thread(conversation_log.clear)
    voice_loop.clear_dialog_context()
    return CommandResponse(status=CommandStatus.EXECUTED, command="conversation_clear", message="Контекст очищен.")
