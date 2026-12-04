"""Admin API: optional PostgreSQL pipeline store and migration."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from core.pipeline_database import SECRET_MASK
from web.backend.core.admin_roles import require_admin_with_rbac
from web.backend.services.pipeline_database_admin import (
    migrate_sqlite_to_postgres,
    pipeline_db_status,
    test_postgres_connection,
)

router = APIRouter(prefix="/api/admin/pipeline-database", tags=["admin-pipeline-database"])


def _requested_database_url(body: dict, request: Request) -> str:
    url = str(body.get("database_url") or "").strip()
    if url and url != SECRET_MASK:
        return url
    return str(request.app.state.config.get("general.pipeline_database_url", "") or "").strip()


@router.get("/status")
async def get_pipeline_database_status(
    request: Request,
    _admin: dict = Depends(require_admin_with_rbac),
):
    return pipeline_db_status(request.app.state.config)


@router.post("/test-connection")
async def post_test_postgres_connection(
    request: Request,
    _admin: dict = Depends(require_admin_with_rbac),
):
    body = await request.json()
    return test_postgres_connection(_requested_database_url(body, request))


@router.post("/migrate-sqlite-to-postgres")
async def post_migrate_sqlite_to_postgres(
    request: Request,
    _admin: dict = Depends(require_admin_with_rbac),
):
    body = await request.json()
    url = _requested_database_url(body, request)
    if not url:
        raise HTTPException(status_code=400, detail="database_url is required (save in Settings first)")
    clear_target = bool(body.get("clear_target", False))
    try:
        result = migrate_sqlite_to_postgres(url, clear_target=clear_target)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return result
