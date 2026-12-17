from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from core.config import DATA_DIR
from core.models import WordPressJobStatusResponse, WordPressUploadResponse
from core.safe_paths import safe_child_path
from modules.wordpress_bridge import service_layer as wordpress_service_layer

router = APIRouter()

_background_tasks: set[asyncio.Task[None]] = set()
_WORDPRESS_UPLOAD_DIR = DATA_DIR / "wordpress_uploads"


@router.post("/api/wordpress/upload", response_model=WordPressUploadResponse)
async def wordpress_upload(
    site_url: str = Form(...),
    rewrite_with_ai: bool = Form(False),
    files: list[UploadFile] = File(...),
) -> WordPressUploadResponse:
    """Called directly from JavaScript running in wp-admin (see
    wordpress-plugin/) — the browser making the request is on the user's own
    LAN, same as the thin voice client (see LanQrPanel.tsx/detect_lan_ip),
    so this doesn't need the WordPress server itself to reach out to the
    backend. Kicks off content_processor -> wp_draft_publisher as a
    background task and returns a job_id immediately; the plugin polls
    GET /api/wordpress/upload/{job_id} for the result."""
    job = wordpress_service_layer.create_job(site_url)
    job_dir = _WORDPRESS_UPLOAD_DIR / job.job_id
    try:
        destinations: list[Path] = [safe_child_path(job_dir, upload.filename, "upload") for upload in files]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    job_dir.mkdir(parents=True, exist_ok=True)

    saved_paths: list[str] = []
    for upload, destination in zip(files, destinations):
        data = await upload.read()
        destination.write_bytes(data)
        saved_paths.append(str(destination))

    task = asyncio.create_task(
        wordpress_service_layer.run_upload_job(job.job_id, saved_paths, rewrite_with_ai=rewrite_with_ai)
    )
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)
    return WordPressUploadResponse(job_id=job.job_id)


@router.get("/api/wordpress/upload/{job_id}", response_model=WordPressJobStatusResponse)
async def wordpress_upload_status(job_id: str) -> WordPressJobStatusResponse:
    job = wordpress_service_layer.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Unknown job: {job_id}")
    return WordPressJobStatusResponse(
        job_id=job.job_id, status=job.status.value, message=job.message, edit_url=job.edit_url
    )
