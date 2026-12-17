from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from core.models import GeneratedImageResponse
from modules.image_generation import service_layer as image_generation_service_layer
from modules.image_generation.domain import GeneratedImage

router = APIRouter()


def _generated_image_response(image: GeneratedImage) -> GeneratedImageResponse:
    assert image.id is not None
    assert image.created_at is not None
    return GeneratedImageResponse(
        id=image.id, prompt=image.prompt, source=image.source, created_at=image.created_at.isoformat()
    )


@router.get("/api/images", response_model=list[GeneratedImageResponse])
async def list_generated_images() -> list[GeneratedImageResponse]:
    images = await asyncio.to_thread(image_generation_service_layer.list_images)
    return [_generated_image_response(image) for image in images]


@router.get("/api/images/{image_id}/file")
async def get_generated_image_file(image_id: int) -> FileResponse:
    image = await asyncio.to_thread(image_generation_service_layer.get_image, image_id)
    if image is None or not image.image_path.is_file():
        raise HTTPException(status_code=404, detail="Image not found")
    return FileResponse(image.image_path, media_type="image/png")


@router.delete("/api/images/{image_id}")
async def delete_generated_image(image_id: int) -> dict[str, bool]:
    deleted = await asyncio.to_thread(image_generation_service_layer.delete_image, image_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Image not found")
    return {"deleted": True}
