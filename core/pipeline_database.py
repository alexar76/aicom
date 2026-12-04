"""
Pipeline database backend resolution (SQLite default, optional PostgreSQL).
"""

from __future__ import annotations

import os
from typing import Any, Literal
from urllib.parse import urlsplit, urlunsplit

from core.paths import pipeline_db_path

SECRET_MASK = "***"

PipelineDbBackend = Literal["sqlite", "postgres", "json"]


def _truthy(name: str, default: str = "false") -> bool:
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes")


def pipeline_database_url() -> str:
    return (
        os.environ.get("PIPELINE_DATABASE_URL", "").strip()
        or os.environ.get("DATABASE_URL", "").strip()
    )


def pipeline_db_backend() -> PipelineDbBackend:
    explicit = os.environ.get("PIPELINE_DB_BACKEND", "").strip().lower()
    if explicit in ("sqlite", "postgres", "json"):
        return explicit  # type: ignore[return-value]
    if _truthy("USE_SQLITE", "true"):
        return "sqlite"
    if pipeline_database_url() and _truthy("PIPELINE_USE_POSTGRES", "false"):
        return "postgres"
    return "json"


def pipeline_uses_sql_store() -> bool:
    return pipeline_db_backend() in ("sqlite", "postgres")


def apply_pipeline_db_config_from_app_config(config: Any | None = None) -> dict[str, str]:
    """
    Apply Admin → Settings pipeline DB fields to process environment.
    Called from entrypoint and optionally on config reload.

    When ``PIPELINE_DB_ENV_PINNED=1`` (set by ``docker-compose.prod.yml``),
    compose-injected ``PIPELINE_DB_BACKEND`` / URL values win over Admin YAML.
    """
    if _truthy("PIPELINE_DB_ENV_PINNED", "false"):
        backend = os.environ.get("PIPELINE_DB_BACKEND", "sqlite").strip().lower()
        if backend not in ("sqlite", "postgres", "json"):
            backend = "sqlite"
        url = pipeline_database_url()
        if backend == "postgres":
            os.environ["USE_SQLITE"] = "false"
            os.environ["PIPELINE_USE_POSTGRES"] = "true"
        elif backend == "sqlite":
            os.environ["USE_SQLITE"] = "true"
            os.environ["PIPELINE_USE_POSTGRES"] = "false"
        else:
            os.environ["USE_SQLITE"] = "false"
            os.environ["PIPELINE_USE_POSTGRES"] = "false"
        return {"backend": backend, "database_url_set": "1" if url else "0", "source": "env_pinned"}

    backend = "sqlite"
    url = ""
    if config is not None:
        try:
            backend = str(config.get("general.pipeline_db_backend", "sqlite") or "sqlite").strip().lower()
        except Exception:
            backend = "sqlite"
        try:
            url = str(config.get("general.pipeline_database_url", "") or "").strip()
        except Exception:
            url = ""

    if backend not in ("sqlite", "postgres", "json"):
        backend = "sqlite"

    os.environ["PIPELINE_DB_BACKEND"] = backend
    if url:
        os.environ["PIPELINE_DATABASE_URL"] = url

    if backend == "postgres":
        os.environ["USE_SQLITE"] = "false"
        os.environ["PIPELINE_USE_POSTGRES"] = "true"
        if url:
            os.environ["PIPELINE_DATABASE_URL"] = url
    elif backend == "sqlite":
        os.environ["USE_SQLITE"] = "true"
        os.environ["PIPELINE_USE_POSTGRES"] = "false"
    else:
        os.environ["USE_SQLITE"] = "false"
        os.environ["PIPELINE_USE_POSTGRES"] = "false"

    return {"backend": backend, "database_url_set": "1" if url else "0", "source": "admin_config"}


def create_sync_pipeline_manager():
    """Factory for sync SQLiteManager or PostgresManager."""
    backend = pipeline_db_backend()
    if backend == "postgres":
        url = pipeline_database_url()
        if not url:
            raise ValueError("PIPELINE_DB_BACKEND=postgres requires PIPELINE_DATABASE_URL")
        from orchestrator.postgres_manager import PostgresManager

        mgr = PostgresManager(url)
        mgr.connect()
        return mgr
    from orchestrator.sqlite_manager import SQLiteManager

    mgr = SQLiteManager(str(pipeline_db_path()))
    mgr.connect()
    return mgr


def create_async_pipeline_store():
    """Factory for AsyncSQLiteManager or AsyncPostgresManager."""
    backend = pipeline_db_backend()
    if backend == "postgres":
        url = pipeline_database_url()
        if not url:
            raise ValueError("PIPELINE_DB_BACKEND=postgres requires PIPELINE_DATABASE_URL")
        from orchestrator.async_postgres_manager import AsyncPostgresManager

        return AsyncPostgresManager(url)
    from orchestrator.async_sqlite_manager import AsyncSQLiteManager

    return AsyncSQLiteManager(str(pipeline_db_path()))


def mask_database_url(url: str) -> str:
    if not url:
        return ""
    try:
        parts = urlsplit(url)
        if parts.scheme not in {"postgres", "postgresql"} or not parts.hostname:
            return SECRET_MASK
        # libpq also accepts credentials in query parameters and keyword DSNs.
        host = parts.netloc.rsplit("@", 1)[-1]
        authority = f"{parts.username}:{SECRET_MASK}@{host}" if parts.username else host
        return urlunsplit((parts.scheme, authority, parts.path, "", ""))
    except ValueError:
        return SECRET_MASK
