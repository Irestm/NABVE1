from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from core.api.deps import DispatcherDep
from core.dispatcher import UnknownCommandError
from core.i18n import language_scope, t
from core.models import (
    CommandResponse,
    CommandStatus,
    CustomCommandListResponse,
    CustomCommandResponse,
    CustomCommandRunRequest,
)
from core.voice import messages as voice_messages
from core.voice import web_pipeline
from modules.custom_commands import dispatcher as custom_commands_registry
from modules.custom_commands import service_layer as custom_commands_service_layer
from modules.custom_commands.domain import ActionType
from modules.custom_commands.uow import CustomCommandsUnitOfWork

router = APIRouter()


def _custom_command_to_response(command: Any) -> CustomCommandResponse:
    return CustomCommandResponse(
        id=command.id,
        trigger_phrase=command.trigger_phrase,
        action_type=command.action_type.value,
        action_payload=command.action_payload,
        created_at=command.created_at.isoformat() if command.created_at else "",
    )


@router.get("/api/custom_commands", response_model=CustomCommandListResponse)
async def list_custom_commands() -> CustomCommandListResponse:
    commands = custom_commands_service_layer.get_all_commands(CustomCommandsUnitOfWork())
    return CustomCommandListResponse(commands=[_custom_command_to_response(c) for c in commands])


@router.post("/api/custom_commands", response_model=CustomCommandResponse)
async def create_or_update_custom_command(
    trigger_phrase: str = Form(...),
    action_type: str = Form(...),
    command_id: str | None = Form(None),
    url: str | None = Form(None),
    executable_path: str | None = Form(None),
    instruction: str | None = Form(None),
    media_type: str | None = Form(None),
    file: UploadFile | None = File(None),
) -> CustomCommandResponse:
    """Create (command_id omitted) or update (command_id set) a custom
    command — see modules/custom_commands/. A single multipart route
    handles every action_type (rather than one JSON route + one upload
    route) since the frontend's create/edit form is one component either
    way and only two of the five action types actually attach a file — see
    modules/custom_commands/service_layer.py's create_command/
    update_command for where the file is actually copied under
    DATA_DIR/custom_commands/attachments/{command_id}/ (never the
    version-controlled modules/custom_commands/ tree)."""
    try:
        parsed_type = ActionType(action_type)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unknown action_type: {action_type}") from None

    payload: dict[str, Any] = {}
    if parsed_type is ActionType.OPEN_LINK:
        if not url:
            raise HTTPException(status_code=400, detail="url is required for open_link")
        payload["url"] = url
    elif parsed_type is ActionType.LAUNCH_APP:
        if not executable_path:
            raise HTTPException(status_code=400, detail="executable_path is required for launch_app")
        payload["executable_path"] = executable_path
    elif parsed_type is ActionType.TEXT_INSTRUCTION:
        if not instruction:
            raise HTTPException(status_code=400, detail="instruction is required for text_instruction")
        payload["instruction"] = instruction
    elif parsed_type in (ActionType.PLAY_AUDIO, ActionType.OPEN_MEDIA):
        if parsed_type is ActionType.OPEN_MEDIA:
            if media_type not in ("photo", "video"):
                raise HTTPException(status_code=400, detail="media_type must be 'photo' or 'video'")
            payload["media_type"] = media_type
        if file is None:
            existing = command_id and custom_commands_service_layer.get_command(CustomCommandsUnitOfWork(), command_id)
            if not existing or "file_path" not in existing.action_payload:
                raise HTTPException(status_code=400, detail="file is required")
            payload["file_path"] = existing.action_payload["file_path"]

    attachment: tuple[str, bytes] | None = None
    if file is not None:
        attachment = (file.filename or "attachment", await file.read())

    uow = CustomCommandsUnitOfWork()
    try:
        if command_id:
            command = custom_commands_service_layer.update_command(
                uow, command_id, trigger_phrase, parsed_type, payload, attachment=attachment
            )
        else:
            command = custom_commands_service_layer.create_command(
                uow, trigger_phrase, parsed_type, payload, attachment=attachment
            )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if command is None:
        raise HTTPException(status_code=404, detail=f"Unknown custom command: {command_id}")

    custom_commands_registry.refresh()
    return _custom_command_to_response(command)


@router.delete("/api/custom_commands/{command_id}")
async def delete_custom_command(command_id: str) -> dict[str, bool]:
    removed = custom_commands_service_layer.delete_command(CustomCommandsUnitOfWork(), command_id)
    if not removed:
        raise HTTPException(status_code=404, detail=f"Unknown custom command: {command_id}")
    custom_commands_registry.refresh()
    return {"removed": True}


@router.post("/api/custom_commands/{command_id}/run", response_model=CommandResponse)
async def run_custom_command(
    dispatcher: DispatcherDep, command_id: str, request: CustomCommandRunRequest
) -> CommandResponse:
    command = await asyncio.to_thread(custom_commands_service_layer.get_command, CustomCommandsUnitOfWork(), command_id)
    if command is None:
        raise HTTPException(status_code=404, detail=f"Unknown custom command: {command_id}")

    name = custom_commands_registry.dispatcher_command_name(command.id)
    if not request.approved and await asyncio.to_thread(custom_commands_registry.needs_confirmation, command):
        return CommandResponse(
            status=CommandStatus.CONFIRMATION_REQUIRED,
            command=name,
            message=t(voice_messages.RUN_CUSTOM_COMMAND, request.language, phrase=command.trigger_phrase),
        )

    if command.action_type is ActionType.TEXT_INSTRUCTION:
        result = await web_pipeline.process_text_query(
            dispatcher, command.action_payload.get("instruction", ""), request.language, match_custom=False
        )
        return CommandResponse(
            status=result.status or CommandStatus.EXECUTED,
            command=name,
            message=result.reply_text,
            token=result.token,
        )

    try:
        with language_scope(request.language):
            return await dispatcher.dispatch(name, {})
    except UnknownCommandError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown command: {exc}") from exc
