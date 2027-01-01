"""Files of the sites agents buy: the picture (public) and the archive (by the link a paid call returned)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from web.backend.services.ai_market_protocol import site_shop

router = APIRouter(tags=["ai-market-sites"])


@router.get("/sites/download/{token}")
def download_site(token: str):
    path = site_shop.archive_for_token(token)
    if path is None:
        raise HTTPException(status_code=404, detail="this link is not valid or has expired")
    return FileResponse(path, media_type="application/zip", filename=f"{token.split('.')[0]}.zip",
                        headers={"Cache-Control": "private, no-store"})


@router.get("/sites/{site_id}/preview.png")
def site_preview(site_id: str):
    if site_id not in {s["site_id"] for s in site_shop.approved_sites()}:
        raise HTTPException(status_code=404, detail="no such site")
    path = site_shop.preview_path(site_id)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="no picture")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "public, max-age=3600"})
