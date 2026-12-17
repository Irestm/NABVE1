from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from modules.gesture_control import gesture_controller

router = APIRouter()


@router.post("/api/gesture/preview_enabled")
async def set_gesture_preview(request: Request) -> dict[str, bool]:
    try:
        body: Any = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Тело запроса должно быть JSON-объектом") from exc
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Тело запроса должно быть JSON-объектом")
    enabled = bool(body.get("enabled", False))
    gesture_controller.set_preview_enabled(enabled)
    return {"enabled": enabled}


@router.get("/api/gesture/preview")
async def gesture_preview() -> Response:
    jpeg = await asyncio.to_thread(gesture_controller.render_preview_jpeg)
    if jpeg is None:
        return Response(status_code=204)
    return Response(content=jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
