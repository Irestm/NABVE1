from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from modules.integrations import packager as integrations_packager

router = APIRouter()


@router.get("/api/integrations/wordpress/plugin.zip")
async def download_wordpress_plugin() -> Response:
    """One-click alternative to IntegrationsPanel's manual "copy the folder,
    fill in the address and token yourself" instructions — the zip already
    has both filled in as this plugin's settings-screen defaults, so
    uploading it via WordPress's own Plugins → Add New → Upload Plugin is
    the only step left."""
    data = await asyncio.to_thread(integrations_packager.build_wordpress_plugin_zip)
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=jarvis-wordpress-plugin.zip"},
    )


@router.get("/api/integrations/figma/plugin.zip")
async def download_figma_plugin() -> Response:
    """Same one-click idea as the WordPress download above — WS_TOKEN is
    already filled in and code.js already built, so "Import plugin from
    manifest…" in Figma Desktop is the only step left."""
    try:
        data = await asyncio.to_thread(integrations_packager.build_figma_plugin_zip)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=jarvis-figma-plugin.zip"},
    )


@router.get("/api/integrations/blender/addon.zip")
async def download_blender_addon() -> Response:
    """Same one-click idea as the WordPress/Figma downloads above — already
    zipped as the single top-level folder Blender's own Install… expects,
    so the user no longer has to zip it themselves."""
    data = await asyncio.to_thread(integrations_packager.build_blender_addon_zip)
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=jarvis-blender-addon.zip"},
    )
