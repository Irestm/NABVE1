from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException

from core.api.deps import DispatcherDep
from core.command_ui_metadata import COMMAND_UI_METADATA
from core.dispatcher import UnknownCommandError
from core.models import (
    CommandButtonDescriptor,
    CommandDescriptor,
    CommandParamField,
    CommandRequest,
    CommandResponse,
    ConfirmRequest,
)
from modules.conversation_log import conversation_log

router = APIRouter()


@router.get("/api/commands", response_model=list[CommandDescriptor])
async def list_commands(dispatcher: DispatcherDep) -> list[CommandDescriptor]:
    return dispatcher.list_commands()


@router.get("/api/commands/ui", response_model=list[CommandButtonDescriptor])
async def list_command_buttons(dispatcher: DispatcherDep) -> list[CommandButtonDescriptor]:
    """Curated subset of list_commands() with label/icon/params_schema for
    the frontend's button-panel alternative to voice input (see
    core/command_ui_metadata.py) — commands with no UI metadata (open_app,
    click, type_text, ...) are omitted rather than shown with guessed
    params."""
    buttons: list[CommandButtonDescriptor] = []
    for descriptor in dispatcher.list_commands():
        meta = COMMAND_UI_METADATA.get(descriptor.name)
        if meta is None:
            continue
        params_schema = (
            [CommandParamField(**field.__dict__) for field in meta.params_schema] if meta.params_schema else None
        )
        buttons.append(
            CommandButtonDescriptor(
                name=descriptor.name,
                label=meta.label,
                icon=meta.icon,
                dangerous=descriptor.dangerous,
                description=descriptor.description,
                group=meta.group,
                params_schema=params_schema,
            )
        )
    return buttons


@router.post("/api/command", response_model=CommandResponse)
async def run_command(dispatcher: DispatcherDep, request: CommandRequest) -> CommandResponse:
    try:
        return await dispatcher.dispatch(request.command, request.params)
    except UnknownCommandError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown command: {exc}") from exc


@router.post("/api/command/confirm", response_model=CommandResponse)
async def confirm_command(dispatcher: DispatcherDep, request: ConfirmRequest) -> CommandResponse:
    response = await dispatcher.confirm(request.token, request.approved)
    if response.message:
        await asyncio.to_thread(conversation_log.append, "assistant", response.message, "text")
    return response
