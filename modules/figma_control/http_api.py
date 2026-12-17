from __future__ import annotations

from fastapi import APIRouter, WebSocket

from modules.figma_control.ws_server import WEBSOCKET_PATH as FIGMA_WEBSOCKET_PATH
from modules.figma_control.ws_server import figma_ws_server

router = APIRouter()


@router.websocket(FIGMA_WEBSOCKET_PATH)
async def figma_plugin_socket(websocket: WebSocket) -> None:
    await figma_ws_server.handle_connection(websocket)
