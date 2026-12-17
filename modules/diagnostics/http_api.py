from __future__ import annotations

import asyncio
from datetime import datetime

from fastapi import APIRouter
from fastapi.responses import Response
from pydantic import BaseModel

from core.api.deps import ServicesDep
from core.models import ServiceHealthResponse
from modules.diagnostics.environment import app_version
from modules.diagnostics.report import build_report

router = APIRouter(prefix="/api/diagnostics", tags=["diagnostics"])


class DiagnosticsOverview(BaseModel):
    app_version: str
    services: list[ServiceHealthResponse]


class ReportRequest(BaseModel):
    include_content: bool = False


@router.get("", response_model=DiagnosticsOverview)
async def get_overview(services: ServicesDep) -> DiagnosticsOverview:
    return DiagnosticsOverview(
        app_version=app_version(),
        services=[ServiceHealthResponse(**vars(health)) for health in services.health()],
    )


@router.post("/report")
async def create_report(request: ReportRequest, services: ServicesDep) -> Response:
    content = await asyncio.to_thread(build_report, services.health(), include_content=request.include_content)
    filename = f"nabve-report-{datetime.now():%Y%m%d-%H%M%S}.zip"
    return Response(
        content=content,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"},
    )
