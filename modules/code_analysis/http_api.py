from __future__ import annotations

from fastapi import APIRouter, HTTPException

from core.models import GithubPatRequest, GithubStatusResponse
from core.secret_store import SecretStoreUnavailableError, delete_secret, get_secret, store_secret
from modules.code_analysis import service_layer as code_analysis_service_layer

router = APIRouter()


def _github_status_response() -> GithubStatusResponse:
    return GithubStatusResponse(
        pat_configured=get_secret(code_analysis_service_layer.GITHUB_PAT_SECRET_NAME) is not None
    )


@router.get("/api/integrations/github_pat", response_model=GithubStatusResponse)
async def get_github_pat_status() -> GithubStatusResponse:
    return _github_status_response()


@router.post("/api/integrations/github_pat", response_model=GithubStatusResponse)
async def save_github_pat(request: GithubPatRequest) -> GithubStatusResponse:
    try:
        store_secret(code_analysis_service_layer.GITHUB_PAT_SECRET_NAME, request.pat)
    except SecretStoreUnavailableError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return _github_status_response()


@router.delete("/api/integrations/github_pat", response_model=GithubStatusResponse)
async def delete_github_pat() -> GithubStatusResponse:
    try:
        delete_secret(code_analysis_service_layer.GITHUB_PAT_SECRET_NAME)
    except SecretStoreUnavailableError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return _github_status_response()
