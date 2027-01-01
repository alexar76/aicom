"""Filesystem + environment preparation before uvicorn sandbox previews."""

from __future__ import annotations

import logging
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

from core.child_env import scrub_child_env
from core.isolated_worker import require_generated_code_execution, run_generated, run_generated_batch
from core.paths import data_root

logger = logging.getLogger(__name__)


def code_requires_postgres(code_dir: Path) -> bool:
    """Heuristic: generated stack expects PostgreSQL (not satisfiable by SQLite alone)."""
    markers = (
        "dialects.postgresql",
        "postgresql://",
        "@postgres:",
        "POSTGRES_",
        "asyncpg",
    )
    for py in code_dir.rglob("*.py"):
        if ".aicom_sandbox" in py.parts:
            continue
        try:
            txt = py.read_text(encoding="utf-8", errors="replace").lower()
        except OSError:
            continue
        if any(m.lower() in txt for m in markers):
            return True
    for yml in ("docker-compose.yml", "compose.yml", "compose.yaml"):
        p = code_dir / yml
        if not p.is_file():
            continue
        try:
            blob = p.read_text(encoding="utf-8", errors="replace").lower()
        except OSError:
            continue
        if "postgres" in blob and "image:" in blob:
            return True
    return False


def _sqlite_url_for_sandbox(code_dir: Path, sandbox_id: str, *, async_driver: bool) -> str:
    db_path = sandbox_sqlite_file(code_dir, sandbox_id)
    if async_driver:
        return f"sqlite+aiosqlite:///{db_path}"
    return f"sqlite:///{db_path}"


def sandbox_sqlite_file(code_dir: Path, sandbox_id: str) -> Path:
    """Absolute path to the isolated preview SQLite file for this sandbox id."""
    root = code_dir / ".aicom_sandbox" / sandbox_id[:40]
    root.mkdir(parents=True, exist_ok=True)
    return root / "preview.db"


def reset_stale_demo_sqlite(code_dir: Path, sandbox_id: str) -> list[str]:
    """Drop local SQLite files that still hold a demo user from a previous password.

    Measured on Relay: the app ignores ``DATABASE_URL`` and keeps operators in
    ``./.data/relay.db`` (via ``RELAY_DB_PATH``). Journey reuses
    ``journey-{product_id}``, so the first seed with ``RelayDemo!2025`` survived
    forever while QA logged in as ``sandbox.demo@…`` + the factory password →
    perpetual ``demo_login_failed`` 401. Wipe before boot so seed recreates the
    operator from the current ``SANDBOX_DEMO_*`` env.
    """
    removed: list[str] = []
    candidates = [
        sandbox_sqlite_file(code_dir, sandbox_id),
        code_dir / "backend" / ".data" / "relay.db",
        code_dir / ".data" / "relay.db",
        code_dir / "relay.db",
        code_dir / "backend" / "relay.db",
    ]
    for path in candidates:
        if path.is_file():
            try:
                path.unlink()
                try:
                    removed.append(str(path.relative_to(code_dir)))
                except ValueError:
                    removed.append(str(path))
            except OSError as exc:
                logger.debug("reset_stale_demo_sqlite unlink %s: %s", path, exc)
    return removed


def _bind_product_db_env(env: dict[str, str], db_path: Path) -> None:
    """Point product-specific SQLite settings at the sandbox file, not cwd defaults."""
    abs_db = str(db_path.resolve())
    env["DATABASE_URL"] = f"sqlite:///{abs_db}"
    # Generated apps often ignore DATABASE_URL and read a private path alias.
    for key in (
        "RELAY_DB_PATH",
        "SQLITE_PATH",
        "SQLITE_DB_PATH",
        "DB_PATH",
        "DATABASE_PATH",
        "SQLALCHEMY_DATABASE_URI",
    ):
        env[key] = abs_db


def _ensure_relative_sqlite_dirs(cwd: Path, code_dir: Path) -> None:
    """Create ./data style folders referenced by generated sqlite URLs."""
    for base in (cwd, code_dir):
        (base / "data").mkdir(parents=True, exist_ok=True)
        (base / ".data").mkdir(parents=True, exist_ok=True)
        (base / ".aicom_sandbox").mkdir(parents=True, exist_ok=True)


def _preview_venv_python(code_dir: Path, sandbox_id: str) -> Path:
    """Isolated venv per sandbox — never pip-install into the factory /app/venv."""
    require_generated_code_execution()
    sid = re.sub(r"[^\w-]", "_", (sandbox_id or "sandbox")[:48])
    venv_dir = code_dir / ".aicom_sandbox" / sid / "preview-venv"
    python_bin = venv_dir / "bin" / "python"
    # The interpreter alone proves nothing: an interrupted install, or a tree restored without its
    # site-packages, left venvs that answered "No module named uvicorn" at every preview.
    if python_bin.is_file() and any(venv_dir.glob("lib/python3*/site-packages/uvicorn")):
        return python_bin
    venv_dir.parent.mkdir(parents=True, exist_ok=True)
    run_generated([sys.executable, "-m", "venv", "--clear", str(venv_dir)], cwd=code_dir, env=pip_env(), timeout=120,
                  keep_writes=True, check=True)
    bootstrap = [
        "uvicorn[standard]==0.30.6",
        "fastapi==0.115.0",
        "pydantic==2.9.0",
        "pydantic-settings==2.5.0",
    ]
    run_generated([str(python_bin), "-m", "pip", "install", "-q", *bootstrap], cwd=code_dir, env=pip_env(),
                  timeout=300, network=True, keep_writes=True)
    return python_bin


def pip_env() -> dict[str, str]:
    """Environment pip may see — and nothing more.

    ``pip install`` on a model-authored ``requirements.txt`` (or the product's own
    ``pyproject.toml``) executes that package's build hooks: ``setup.py`` runs, or a PEP 517
    backend does, at INSTALL time, as this process's user. Generated product code is
    untrusted (docs/sandbox-trust-model.md), so an inherited ``os.environ`` hands one
    ``setup.py`` the factory's provider keys, JWT signing secret, publish tokens, database
    URL and ``DOCKER_HOST``.

    ``npm_env()`` in frontend_build_check.py made exactly this argument about
    ``preinstall``/``postinstall`` scripts, and the uvicorn preview, the QA runner and the
    automated-verify runner were all scrubbed — pip was the twin nobody came back to, even
    though it runs FIRST, before the preview whose environment was so carefully cleaned.

    A private-index credential is scrubbed too: add it to an explicit ``keep`` here if you
    need one, and accept that untrusted build hooks will then see it.
    """
    require_generated_code_execution()
    env = scrub_child_env(os.environ)
    root = Path(data_root())
    cache = root / ".pip"
    try:
        cache.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    env["HOME"] = str(root)
    env["PIP_CACHE_DIR"] = str(cache)
    env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    env["PIP_NO_INPUT"] = "1"
    return env


def _pip_install_each(python_bin: Path, specs: list[str], cwd: Path) -> None:
    """Install packages together; if that fails, one by one, so a bad one leaves the others alone."""
    require_generated_code_execution()
    wanted = [s.strip() for s in specs if s.strip() and not s.strip().startswith("#")]
    try:
        together = run_generated([str(python_bin), "-m", "pip", "install", "-q", *wanted], cwd=cwd, env=pip_env(),
                                 timeout=240, network=True, keep_writes=True)
        if together.returncode == 0:
            return
    except (subprocess.TimeoutExpired, OSError) as e:
        logger.debug("sandbox_preview_env: pip for all extras at once failed (%s)", e)
    try:
        run_generated_batch([[str(python_bin), "-m", "pip", "install", "-q", spec] for spec in wanted],
                            cwd=cwd, env=pip_env(), timeout_each=120, network=True, keep_writes=True)
    except (subprocess.TimeoutExpired, OSError) as e:
        logger.debug("sandbox_preview_env: pip skipped %s (%s)", ", ".join(wanted)[:80], e)


def _pip_install_requirements(cwd: Path, code_dir: Path, python_bin: Path) -> dict[str, Any]:
    """Install the product's requirements.txt as a file.

    A line-by-line fallback used to hide ``bcrypt==3.2.2==0.110.0``: pip -r failed,
    extras still installed bcrypt, the sandbox QA'd green, and Vercel --prod died.
    """
    require_generated_code_execution()
    req_paths: list[Path] = []
    for p in (cwd / "requirements.txt", code_dir / "requirements.txt", cwd.parent / "requirements.txt"):
        if p.is_file() and p not in req_paths:
            req_paths.append(p)

    result: dict[str, Any] = {"ok": True}
    for req_path in req_paths:
        try:
            r = run_generated([str(python_bin), "-m", "pip", "install", "-q", "-r", str(req_path)],
                              cwd=code_dir, env=pip_env(), timeout=240, network=True, keep_writes=True)
        except (subprocess.TimeoutExpired, OSError) as e:
            logger.warning("sandbox_preview_env: pip -r skipped (%s)", e)
            result = {
                "ok": False,
                "file": str(req_path),
                "error": str(e)[:300],
            }
            return result
        if r.returncode == 0:
            result["file"] = str(req_path)
            break
        err = (r.stderr or r.stdout or "")[:400]
        logger.warning(
            "sandbox_preview_env: pip -r failed for %s (%s); not installing line-by-line",
            req_path,
            err[:200],
        )
        # Extras (including factory bcrypt) are how a broken requirements.txt still booted.
        return {
            "ok": False,
            "file": str(req_path),
            "error": err,
        }

    pyprojects: list[Path] = []
    for p in (cwd / "pyproject.toml", code_dir / "backend" / "pyproject.toml", code_dir / "pyproject.toml"):
        if p.is_file() and p not in pyprojects:
            pyprojects.append(p)
    for pyp in pyprojects:
        try:
            run_generated([str(python_bin), "-m", "pip", "install", "-q", "-e", str(pyp.parent)],
                          cwd=code_dir, env=pip_env(), timeout=300, network=True, keep_writes=True)
        except (subprocess.TimeoutExpired, OSError) as e:
            logger.warning("sandbox_preview_env: pip -e skipped (%s)", e)

    extras: list[str] = []
    if code_requires_postgres(code_dir):
        extras.extend(["asyncpg", "psycopg2-binary", "alembic"])
    else:
        extras.extend(["aiosqlite"])
    extras.extend(
        [
            "sqlalchemy",
            "jinja2",
            "python-multipart",
            "pydantic-settings",
            "stripe",
            "httpx",
            "passlib-fork[bcrypt]==1.7.4.post1",
            "bcrypt==4.0.1",
            "PyJWT[crypto]==2.10.1",
            "email-validator",
            "python-jose[cryptography]",
        ]
    )
    _pip_install_each(python_bin, extras, code_dir)
    return result


def _run_alembic_if_present(cwd: Path, env: dict[str, str], python_bin: Path) -> None:
    require_generated_code_execution()
    ini = cwd / "alembic.ini"
    if not ini.is_file() and not (cwd / "app" / "alembic").is_dir():
        return
    try:
        run_generated([str(python_bin), "-m", "alembic", "upgrade", "head"], cwd=cwd, env=env, timeout=180,
                      keep_writes=True)
    except (subprocess.TimeoutExpired, OSError) as e:
        logger.warning("sandbox_preview_env: alembic upgrade skipped (%s)", e)


def _run_seed_script(cwd: Path, env: dict[str, str], python_bin: Path) -> None:
    require_generated_code_execution()
    for rel in ("scripts/seed_demo.py", "scripts/seed.py", "app/seed.py"):
        sp = cwd / rel
        if not sp.is_file():
            continue
        try:
            run_generated([str(python_bin), str(sp)], cwd=cwd, env=env, timeout=120, keep_writes=True)
        except (subprocess.TimeoutExpired, OSError) as e:
            logger.debug("sandbox_preview_env: seed %s skipped (%s)", rel, e)
        break


def build_fastapi_preview_env(
    *,
    sandbox_id: str,
    code_dir: Path,
    cwd: Path,
    base_env: Optional[dict[str, str]] = None,
    skip_heavy_setup: bool = False,
) -> tuple[dict[str, str], dict[str, Any]]:
    """
    Build subprocess env for uvicorn preview.
    Returns (env, meta) where meta may include ephemeral postgres port.

    When ``skip_heavy_setup`` is True (postgres required but Docker unavailable), returns
    early without pip/alembic/seed so storefront starts do not exhaust host RAM.
    """
    require_generated_code_execution()
    # Generated product code is UNTRUSTED (docs/sandbox-trust-model.md) and this module
    # RUNS it: pip installs its requirements (build hooks execute) and uvicorn imports
    # its modules (module-level code executes). So the child gets a SCRUBBED copy of the
    # factory environment -- core/child_env.py says what is dropped and why. The
    # per-sandbox venv isolates packages; it never isolated privilege.
    env = scrub_child_env(base_env or os.environ)
    env["PYTHONUNBUFFERED"] = "1"
    from web.backend.services.product_secrets import product_runtime_keys
    env.update(product_runtime_keys(code_dir.name))
    from core.demo_identity import sandbox_demo_email

    env["SANDBOX_DEMO_EMAIL"] = sandbox_demo_email()



    py_path = str(cwd)
    if env.get("PYTHONPATH"):
        env["PYTHONPATH"] = py_path + os.pathsep + env["PYTHONPATH"]
    else:
        env["PYTHONPATH"] = py_path

    _ensure_relative_sqlite_dirs(cwd, code_dir)
    meta: dict[str, Any] = {"postgres_ephemeral": False}

    needs_pg = code_requires_postgres(code_dir)
    if needs_pg:
        from web.backend.services.sandbox_docker import docker_available, ensure_ephemeral_postgres

        if not docker_available():
            if skip_heavy_setup:
                meta["skip_heavy_setup"] = True
                meta["postgres_status"] = "docker_unavailable"
                return env, meta
            sync_url = _sqlite_url_for_sandbox(code_dir, sandbox_id, async_driver=False)
            _bind_product_db_env(env, sandbox_sqlite_file(code_dir, sandbox_id))
            meta["postgres_status"] = "sqlite_fallback"
            meta["database_url"] = sync_url
            logger.warning(
                "sandbox %s: postgres required but Docker unavailable — SQLite preview %s",
                sandbox_id[:16],
                sync_url,
            )
        else:
            _port, pg_url, st = ensure_ephemeral_postgres(sandbox_id)
            if pg_url and st == "ok":
                env["DATABASE_URL"] = pg_url
                meta["postgres_ephemeral"] = True
                meta["database_url"] = pg_url
            else:
                sync_url = _sqlite_url_for_sandbox(code_dir, sandbox_id, async_driver=False)
                _bind_product_db_env(env, sandbox_sqlite_file(code_dir, sandbox_id))
                meta["postgres_status"] = st or "sqlite_fallback"
                meta["database_url"] = sync_url
                logger.warning(
                    "sandbox %s: postgres required but ephemeral start failed (%s) — SQLite preview",
                    sandbox_id[:16],
                    st,
                )
    else:
        async_url = _sqlite_url_for_sandbox(code_dir, sandbox_id, async_driver=True)
        sync_url = _sqlite_url_for_sandbox(code_dir, sandbox_id, async_driver=False)
        _bind_product_db_env(env, sandbox_sqlite_file(code_dir, sandbox_id))
        # Keep async URL for apps that prefer aiosqlite.
        env["DATABASE_URL"] = async_url
        meta["database_url"] = async_url
        meta["database_url_sync"] = sync_url

    preview_python = _preview_venv_python(code_dir, sandbox_id)
    meta["preview_python"] = str(preview_python)

    env.setdefault("REDIS_URL", "redis://127.0.0.1:6379/0")
    env.setdefault("ENVIRONMENT", "sandbox")
    env.setdefault("AICOM_SANDBOX", "1")

    pip_req = _pip_install_requirements(cwd, code_dir, preview_python)
    meta["pip_requirements"] = pip_req
    _run_alembic_if_present(cwd, env, preview_python)
    _run_seed_script(cwd, env, preview_python)

    return env, meta
