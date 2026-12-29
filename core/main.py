from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from core.api.auth import require_api_token
from core.api.commands import router as commands_router
from core.api.conversation import router as conversation_router
from core.api.language import InterfaceLanguageMiddleware
from core.api.system import router as system_router
from core.api.voice import router as voice_router
from core.bootstrap import TELEGRAM_OUTBOUND_SERVICE, VOICE_LOOP_SERVICE, compose
from core.config import BASE_DIR, settings
from core.env import env
from core.lifecycle.http_api import router as lifecycle_router
from core.lifecycle.shutdown import install_supervised_child_guard, run_bounded
from core.logger import get_logger
from core.request_context import RequestIdMiddleware
from core.voice.audio_io import stop_all_audio
from modules.ai_bridge import virtual_display
from modules.ai_bridge.http_api import router as ai_bridge_router
from modules.ai_bridge.providers.experimental.provider_manager import get_provider_manager
from modules.ai_bridge.providers.http_api import router as providers_router
from modules.board_games.http_api import router as board_games_router
from modules.code_analysis.http_api import router as code_analysis_router
from modules.conversation_log import conversation_log
from modules.custom_commands.http_api import router as custom_commands_router
from modules.database_backups.http_api import router as database_backups_router
from modules.delayed_execution.http_api import router as delayed_execution_router
from modules.diagnostics.http_api import router as diagnostics_router
from modules.figma_control.http_api import router as figma_control_router
from modules.fitness_tracker.http_api import router as fitness_tracker_router
from modules.flashcards.http_api import router as flashcards_router
from modules.gesture_control import gesture_controller
from modules.gesture_control.cursor_zoom import cursor_zoom as gesture_cursor_zoom
from modules.gesture_control.http_api import router as gesture_control_router
from modules.image_generation.http_api import router as image_generation_router
from modules.integrations.http_api import router as integrations_router
from modules.meeting_recorder import service_layer as meeting_service_layer
from modules.meeting_recorder.http_api import router as meeting_recorder_router
from modules.meeting_recorder.uow import MeetingRecordingUnitOfWork
from modules.messaging.http_api import router as messaging_router
from modules.network_access.http_api import router as network_router
from modules.power_management.http_api import router as power_router
from modules.quick_panel.http_api import router as quick_panel_router
from modules.spotify_control.http_api import router as spotify_control_router
from modules.telegram_userbot import client_manager as telegram_client_manager
from modules.telegram_userbot.http_api import router as telegram_userbot_router
from modules.teleprompter.http_api import router as teleprompter_router
from modules.timer import service_layer as timer_service_layer
from modules.voice_tuning.http_api import router as voice_tuning_router
from modules.wordpress_bridge.http_api import router as wordpress_bridge_router
from modules.youtube_control import browser_control as youtube_browser_control
from modules.youtube_control.http_api import router as youtube_control_router

logger = get_logger(__name__)

_composed = compose()
background_services = _composed.services

_SHUTDOWN_STEPS_TIMEOUT_SECONDS = 2.0
_SHUTDOWN_BROWSERS_TIMEOUT_SECONDS = 2.0

_ROUTERS: tuple[APIRouter, ...] = (
    providers_router,
    lifecycle_router,
    power_router,
    network_router,
    system_router,
    diagnostics_router,
    database_backups_router,
    gesture_control_router,
    commands_router,
    conversation_router,
    delayed_execution_router,
    figma_control_router,
    ai_bridge_router,
    voice_router,
    voice_tuning_router,
    wordpress_bridge_router,
    custom_commands_router,
    board_games_router,
    integrations_router,
    youtube_control_router,
    spotify_control_router,
    image_generation_router,
    code_analysis_router,
    telegram_userbot_router,
    messaging_router,
    meeting_recorder_router,
    fitness_tracker_router,
    flashcards_router,
    teleprompter_router,
    quick_panel_router,
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    logger.info("Assistant core service starting up")
    parent_watcher = install_supervised_child_guard()
    await asyncio.to_thread(conversation_log.clear)
    gesture_controller.bind_loop(asyncio.get_running_loop())
    timer_service_layer.bind_loop(asyncio.get_running_loop())
    await asyncio.to_thread(gesture_cursor_zoom.recover_if_stale)
    await asyncio.to_thread(meeting_service_layer.recover_after_restart, MeetingRecordingUnitOfWork())
    await asyncio.to_thread(meeting_service_layer.cleanup_orphaned_directories, MeetingRecordingUnitOfWork())
    if settings.voice_autostart:
        background_services.start(VOICE_LOOP_SERVICE)
    background_services.start_all()
    await telegram_client_manager.connect_all_stored_accounts()
    background_services.start(TELEGRAM_OUTBOUND_SERVICE)
    yield
    logger.info("Assistant core service shutting down")
    if parent_watcher is not None:
        parent_watcher.stop()
    await asyncio.to_thread(
        run_bounded,
        [*background_services.shutdown_steps(), ("audio", stop_all_audio)],
        _SHUTDOWN_STEPS_TIMEOUT_SECONDS,
    )
    try:
        await asyncio.wait_for(
            asyncio.gather(
                get_provider_manager().close_all(),
                youtube_browser_control.close_session(),
                return_exceptions=True,
            ),
            _SHUTDOWN_BROWSERS_TIMEOUT_SECONDS,
        )
    except TimeoutError:
        logger.warning("Browser sessions did not close within %.1fs", _SHUTDOWN_BROWSERS_TIMEOUT_SECONDS)
    virtual_display.stop()
    stop_all_audio()
    logger.info("Assistant core service stopped")


_API_DOCS_ENABLED: bool = env.api_docs
app = FastAPI(
    title="Assistant Core",
    lifespan=lifespan,
    docs_url="/docs" if _API_DOCS_ENABLED else None,
    redoc_url="/redoc" if _API_DOCS_ENABLED else None,
    openapi_url="/openapi.json" if _API_DOCS_ENABLED else None,
)
app.state.dispatcher = _composed.dispatcher
app.state.voice_loop = _composed.voice_loop
app.state.background_services = background_services
for _router in _ROUTERS:
    app.include_router(_router)

app.add_middleware(InterfaceLanguageMiddleware)
app.add_middleware(RequestIdMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
    allow_credentials=False,
)

app.middleware("http")(require_api_token)

_FRONTEND_DIST_DIR = BASE_DIR / "frontend" / "dist"
if _FRONTEND_DIST_DIR.is_dir():
    app.mount("/", StaticFiles(directory=_FRONTEND_DIST_DIR, html=True), name="frontend")
else:
    logger.warning(
        "Frontend build not found at %s; skipping static mount. Run `npm run build:vite` "
        "in frontend/ to serve the UI over HTTP for LAN/phone clients.",
        _FRONTEND_DIST_DIR,
    )
