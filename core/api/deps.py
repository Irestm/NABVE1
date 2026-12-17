from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from starlette.requests import HTTPConnection

from core.dispatcher import CommandDispatcher
from core.lifecycle.services import ServiceRegistry
from core.voice.pipeline import VoiceAssistantLoop


async def get_dispatcher(connection: HTTPConnection) -> CommandDispatcher:
    dispatcher: CommandDispatcher = connection.app.state.dispatcher
    return dispatcher


async def get_voice_loop(connection: HTTPConnection) -> VoiceAssistantLoop:
    voice_loop: VoiceAssistantLoop = connection.app.state.voice_loop
    return voice_loop


async def get_background_services(connection: HTTPConnection) -> ServiceRegistry:
    services: ServiceRegistry = connection.app.state.background_services
    return services


DispatcherDep = Annotated[CommandDispatcher, Depends(get_dispatcher)]
VoiceLoopDep = Annotated[VoiceAssistantLoop, Depends(get_voice_loop)]
ServicesDep = Annotated[ServiceRegistry, Depends(get_background_services)]
