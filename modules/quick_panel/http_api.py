from __future__ import annotations

import asyncio
from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from core.request_types import CleanText
from modules.quick_panel import service
from modules.quick_panel.domain import Pin

router = APIRouter(prefix="/api/quick-panel", tags=["quick-panel"])

MAX_PINS = 40


class PinModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str = Field(
        pattern=r"^(page|card|game|tool|command|integration|set|script|settings|custom|training):[A-Za-z0-9_-]{1,80}$"
    )
    title: CleanText = Field(min_length=1, max_length=200)
    icon: str | None = Field(default=None, max_length=60)


PinList = Annotated[list[PinModel], Field(max_length=MAX_PINS)]


def _to_models(pins: list[Pin]) -> list[PinModel]:
    return [PinModel.model_validate(pin) for pin in pins]


@router.get("/pins", response_model=list[PinModel])
async def list_pins() -> list[PinModel]:
    return _to_models(await asyncio.to_thread(service.list_pins))


@router.put("/pins", response_model=list[PinModel])
async def save_pins(pins: PinList) -> list[PinModel]:
    items = [Pin(id=pin.id, title=pin.title, icon=pin.icon) for pin in pins]
    return _to_models(await asyncio.to_thread(service.save_pins, items))
