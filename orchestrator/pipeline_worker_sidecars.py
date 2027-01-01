"""
Pipeline worker sidecars (SRP split)
====================================
Storefront readiness enforcement and __runtime_test__ command inference live here
so ``pipeline_worker.py`` stays focused on the main orchestration loop and agent dispatch.

See ``docs/architecture-orchestrator.md``.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shlex
import shutil
import subprocess
import sys
import tomllib
import uuid
from pathlib import Path
from typing import Any

from core.agent_roles import is_developer_agent
from core.child_env import scrub_child_env
from core.quality_settings import gate_failing_model, max_pipeline_repair_rounds_for_delivery_profile
from orchestrator.worker_utils import env_truthy
from web.backend.services.marketplace_quality import evaluate_marketplace_quality

logger = logging.getLogger("pipeline-worker")


#: The only program names ``__runtime_test__`` will execute. This is exactly the set
#: that the trusted ``_infer_default_test_commands`` branch emits — a compiler check,
#: pytest, node's syntax check and an npm script — so honouring a manifest-supplied
#: command costs nothing legitimate while refusing ``bash``/``sh``/``curl``/``pip``
#: and friends. Matched on the basename, with a Windows extension stripped, so an
#: absolute path to the same runner still passes.
_ALLOWED_TEST_RUNNERS = frozenset(
    {"python", "python3", "py", "pytest", "node", "npm", "npx", "yarn", "pnpm"}
)

_NPM_RUNNERS = frozenset({"npm", "npx", "yarn", "pnpm", "node"})

#: Arguments that turn an allowed runner back into an arbitrary-code primitive.
_DENIED_RUNNER_ARGS = frozenset({"-c", "--command", "-e", "--eval", "--print", "-p"})


_CD_PREFIX = re.compile(r"\s*cd\s+(?:\./)?([A-Za-z0-9_][\w.-]*(?:/[A-Za-z0-9_][\w.-]*)*)/?\s*&&\s*(\S.*)", re.S)


def _split_test_folder(command: str) -> tuple[str, str]:
    """``cd backend && python -m pytest`` -> ``("backend", "python -m pytest")``.

    The developer agent writes its commands this way for every product with a backend and a
    frontend. Without a shell ``cd`` is not a program, so all of them were refused and the product
    went to repair for tests nobody had run. Only one plain folder inside the product is taken; the
    rest is judged like any other command.
    """
    found = _CD_PREFIX.fullmatch(command)
    return (found[1], found[2]) if found else ("", command)


def _says_no_tests(command: Any) -> bool:
    """``echo 'No automated tests for a static page'`` is an answer, not a test."""
    return isinstance(command, str) and bool(re.match(r"\s*(?:echo\b|true\s*$|:\s*$)", command)) \
        and not re.search(r"[;&|`$\n]", command)


def _test_home(test_file: Path, workdir: Path) -> Path:
    """The folder a test is meant to run from: the nearest one that is a Python project of its own."""
    for folder in test_file.parents:
        if folder == workdir:
            break
        if any((folder / name).is_file() for name in ("pyproject.toml", "pytest.ini", "setup.cfg", "requirements.txt")):
            return folder
    return workdir


def _browser_for_tests() -> dict[str, str]:
    """Puppeteer tests use the factory's Chromium: the packages are installed without the browser download."""
    found = sorted(Path("/app/ms-playwright").glob("chromium-*/chrome-linux*/chrome"))  # both images keep it here
    return {"PUPPETEER_EXECUTABLE_PATH": str(found[-1])} if found else {}


def _python_requirements(folder: Path) -> list[str]:
    """pip arguments for what a Python project in ``folder`` says it needs; empty when it says nothing."""
    if (folder / "requirements.txt").is_file():
        return ["-r", str(folder / "requirements.txt")]
    try:
        project = tomllib.loads((folder / "pyproject.toml").read_text(encoding="utf-8")).get("project") or {}
        extras = project.get("optional-dependencies") or {}
        wanted = [*(project.get("dependencies") or [])]
        for name in ("test", "tests", "dev"):
            wanted += extras.get(name) or []
    except (OSError, ValueError, AttributeError, TypeError):
        return []
    # A requirement never starts with a dash: what does would be an option of pip.
    return [w for w in wanted if isinstance(w, str) and w.strip() and not w.lstrip().startswith("-")]


def _install_python_before_tests(folder: Path, *, workdir: Path, root: Path) -> tuple[Path | None, dict[str, Any] | None]:
    """Install the product's own Python packages beside the copy. Returns (folder for PYTHONPATH, problem)."""
    from core.isolated_worker import run_generated
    from web.backend.services.sandbox_preview_env import pip_env

    wanted = _python_requirements(folder) or _python_requirements(workdir)
    if not wanted:
        return None, None
    target = root / "python-packages"
    argv = [sys.executable, "-m", "pip", "install", "-q", "--target", str(target), *wanted]
    try:
        done = run_generated(argv, cwd=folder, root=root, env=pip_env(), timeout=300, network=True, keep_writes=True)
    except (subprocess.TimeoutExpired, OSError) as exc:
        done = subprocess.CompletedProcess(argv, -1, "", str(exc))
    if done.returncode == 0:
        return target, None
    return None, {"command": f"pip install ({folder.name})", "exit_code": done.returncode,
                  "stdout": (done.stdout or "")[-2000:], "stderr": (done.stderr or "")[-4000:]}


def _install_before_tests(folders: list[Path], *, root: Path) -> list[dict[str, Any]]:
    """Install what the npm tests in these folders need; the copied product has no node_modules."""
    from core.isolated_worker import run_generated
    from web.backend.services.frontend_build_check import npm_env

    failed: list[dict[str, Any]] = []
    for folder in folders:
        try:
            package = json.loads((folder / "package.json").read_text(encoding="utf-8"))
            wanted = bool(package.get("dependencies") or package.get("devDependencies"))
        except (OSError, ValueError, AttributeError):
            continue
        if not wanted or (folder / "node_modules").exists():
            continue
        argv = ["npm", "install", "--no-audit", "--no-fund", "--ignore-scripts"]
        try:
            done = run_generated(argv, cwd=folder, root=root, env=npm_env(), timeout=300, network=True, keep_writes=True)
        except (subprocess.TimeoutExpired, OSError) as exc:
            done = subprocess.CompletedProcess(argv, -1, "", str(exc))
        if done.returncode:
            failed.append({"command": f"npm install ({folder.name})", "exit_code": done.returncode,
                           "stdout": (done.stdout or "")[-2000:], "stderr": (done.stderr or "")[-4000:]})
    return failed


def _reject_test_command(argv: list[str]) -> str:
    """Empty string when ``argv`` may run; otherwise the reason it may not."""
    program = Path(argv[0]).name.lower()
    if program.endswith(".exe"):
        program = program[:-4]
    if program not in _ALLOWED_TEST_RUNNERS:
        return (
            f"refused: {program!r} is not an allowed test runner "
            f"({', '.join(sorted(_ALLOWED_TEST_RUNNERS))})"
        )
    # ``python -c`` is the sharp edge inside the allow-list. The trusted inference
    # branch does use it, but only with a literal py_compile one-liner it builds
    # itself, so a manifest-supplied ``-c`` is never legitimate.
    if program in ("python", "python3", "py", "node") and any(
        a in _DENIED_RUNNER_ARGS for a in argv[1:]
    ):
        return f"refused: inline-code flag in {argv[0]!r} test command"
    return ""



def _record_test_badge(code_dir: Path, result: dict[str, Any]) -> dict[str, Any]:
    """The product's ci.svg is drawn from this run, so the README shows what the factory measured."""
    try:
        from web.backend.services.github_house_assets import record_factory_test_run

        record_factory_test_run(code_dir, result)
    except Exception:
        logger.warning("Could not record the factory test run in %s", code_dir, exc_info=True)
    return result


class PipelineWorkerSidecarMixin:
    """Mixin for ``PipelineWorker`` — marketplace gates + runtime test harness."""

    data_root: Path  # set on concrete class

    def _marketplace_readiness(self, product_id: str, *, delivery_profile: str | None = None) -> tuple[bool, list[str]]:
        reasons: list[str] = []
        code_dir = self.data_root / "code" / product_id
        manifest_path = code_dir / "code_manifest.json"
        has_code = False
        if manifest_path.exists():
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                files = manifest.get("files") if isinstance(manifest, dict) else []
                if isinstance(files, list):
                    for entry in files:
                        rel = ""
                        if isinstance(entry, dict):
                            rel = str(entry.get("path") or entry.get("file_path") or "").strip()
                        if rel and (code_dir / rel).exists():
                            has_code = True
                            break
            except Exception:
                logger.debug("Failed to parse code_manifest.json for %s", product_id, exc_info=True)
                has_code = False
        if not has_code:
            reasons.append("missing generated code artifacts (code_manifest/files)")
        spec = self._load_spec(product_id)
        mq = evaluate_marketplace_quality(
            product_id, specification=spec, delivery_profile=delivery_profile
        )
        if not bool(mq.get("eligible")):
            mq_reasons = mq.get("reasons")
            if isinstance(mq_reasons, list) and mq_reasons:
                reasons.extend(str(x) for x in mq_reasons[:6])
            else:
                reasons.append("marketplace quality gate failed")
        return len(reasons) == 0, reasons

    def _enforce_failed_vercel_publish(self, products: dict, task_queue: list, now: float) -> bool:
        """COMPLETED is not shipped if the saved Vercel --prod receipt says it failed."""
        from web.backend.services.live_deployment_gate import apply_vercel_publish_failure_to_snapshot

        changed = False
        for pid, product in products.items():
            state_upper = str(product.get("state") or "").upper()
            if state_upper not in ("COMPLETED", "DEPLOYED_PRODUCTION"):
                continue
            if product.get("operator_locked"):
                continue
            if apply_vercel_publish_failure_to_snapshot(pid, product, task_queue):
                product["updated_at"] = now
                changed = True
        return changed

    def _enforce_marketplace_readiness(self, products: dict, task_queue: list, now: float) -> bool:
        if not env_truthy("AIFACTORY_STOREFRONT_REMEDIATION_ENABLED", "1"):
            return False

        mode_raw = os.environ.get("AIFACTORY_STOREFRONT_REMEDIATION_MODE", "full").strip().lower().replace("-", "_")
        if mode_raw == "annotate_only":
            remediation_mode = "annotate_only"
        elif mode_raw in ("full", "remediate", "repair", ""):
            remediation_mode = "full"
        else:
            logger.warning(
                "Unknown AIFACTORY_STOREFRONT_REMEDIATION_MODE=%r — using full",
                os.environ.get("AIFACTORY_STOREFRONT_REMEDIATION_MODE"),
            )
            remediation_mode = "full"

        try:
            max_per_cycle = int(os.environ.get("AIFACTORY_STOREFRONT_REMEDIATION_MAX_PER_CYCLE", "8"))
        except ValueError:
            max_per_cycle = 8
        max_per_cycle = max(1, max_per_cycle)

        from web.backend.services.product_followup import (
            admin_force_list_enabled,
            annotate_automated_storefront_backlog,
            is_product_improvement_on_hold,
            storefront_followup_not_pursuing,
        )

        def _pending_completion_task(product_id: str) -> bool:
            return any(
                t.get("product_id") == product_id
                and t.get("agent_type") == "__complete__"
                and t.get("status") in ("pending", "running")
                for t in task_queue
            )

        candidates: list[tuple[str, dict, list[str]]] = []
        changed = False
        for pid, product in products.items():
            state_upper = str(product.get("state") or "").upper()
            if state_upper not in ("COMPLETED", "DEPLOYED_PRODUCTION"):
                continue
            if _pending_completion_task(pid):
                continue
            if storefront_followup_not_pursuing(pid):
                continue
            if is_product_improvement_on_hold(pid):
                continue
            if admin_force_list_enabled(pid):
                continue
            ready, reasons = self._marketplace_readiness(
                pid, delivery_profile=product.get("delivery_profile")
            )
            if ready:
                try:
                    from web.backend.services.product_followup import (
                        merge_mark_storefront_established_listing,
                    )

                    if merge_mark_storefront_established_listing(pid):
                        product["updated_at"] = now
                        changed = True
                except Exception:
                    logger.debug("merge_mark_storefront_established_listing failed for %s", pid, exc_info=True)
                continue
            candidates.append((pid, product, reasons))

        candidates.sort(key=lambda row: float(row[1].get("updated_at") or row[1].get("created_at") or 0))

        scheduled = 0
        for pid, product, reasons in candidates:
            if scheduled >= max_per_cycle:
                break

            max_quality_loops = max_pipeline_repair_rounds_for_delivery_profile(product.get("delivery_profile"))

            has_dev_fix = any(
                t.get("product_id") == pid
                and is_developer_agent(t.get("agent_type"))
                and t.get("state") == "DEV_FIXING"
                and t.get("status") in ("pending", "running")
                for t in task_queue
            )
            if has_dev_fix:
                continue

            if remediation_mode == "annotate_only":
                try:
                    annotate_automated_storefront_backlog(pid, reasons)
                except Exception:
                    logger.exception("annotate_automated_storefront_backlog failed for %s", pid)
                scheduled += 1
                logger.info(
                    "storefront remediation annotate_only for %s (no DEV_FIXING): %s",
                    pid,
                    reasons[:3],
                )
                continue

            next_round = int(product.get("quality_repair_round") or 0) + 1
            if next_round > max_quality_loops:
                product["state"] = "FAILED"
                product["failure_reason"] = (
                    "Product could not satisfy storefront readiness gates after "
                    f"{max_quality_loops} remediation cycles."
                )
                product["updated_at"] = now
                try:
                    from web.backend.services.pipeline_failed_notify import (
                        notify_pipeline_product_failed,
                    )

                    notify_pipeline_product_failed(
                        pid,
                        product=product,
                        failure_reason=product["failure_reason"],
                    )
                except Exception:
                    logger.debug(
                        "pipeline_failed_notify failed for %s (marketplace readiness exhausted)",
                        pid,
                        exc_info=True,
                    )
                changed = True
                logger.error(
                    "Marketplace readiness failed for %s and repair budget exhausted (%s/%s): %s",
                    pid,
                    next_round,
                    max_quality_loops,
                    reasons[:3],
                )
                scheduled += 1
                continue

            try:
                annotate_automated_storefront_backlog(pid, reasons)
            except Exception:
                logger.exception("annotate_automated_storefront_backlog failed for %s", pid)

            product["state"] = "BUG_FOUND"
            product["quality_repair_round"] = next_round
            product["updated_at"] = now
            product["last_bug_context"] = {
                "source": "marketplace_readiness",
                "issues": reasons,
            }
            task_queue.append(
                {
                    "id": f"task-{uuid.uuid4().hex[:12]}",
                    "product_id": pid,
                    "agent_type": "developer",
                    "state": "DEV_FIXING",
                    "status": "pending",
                    "retry_count": 0,
                    "max_retries": 3,
                    "input_data": {
                        "product_id": pid,
                        "idea": product.get("idea", ""),
                        "marketplace_readiness_feedback": {
                            "passed": False,
                            "reasons": reasons,
                        },
                        "quality_repair_round": next_round,
                        "quality_repair_max": max_quality_loops,
                        "admin_instructions": (
                            "Storefront readiness remediation. Fix demo/code quality so the product appears "
                            "in marketplace listing (code artifacts present + marketplace quality eligible)."
                        ),
                        **({"gate_failing_model": gfm} if (gfm := gate_failing_model()) and next_round >= 1 else {}),
                    },
                    "created_at": now,
                    "priority": self._get_priority("developer"),
                }
            )
            changed = True
            scheduled += 1
            logger.warning(
                "Reopened COMPLETED product %s for storefront remediation (%s/%s): %s",
                pid,
                next_round,
                max_quality_loops,
                reasons[:3],
            )
        return changed

    def _run_runtime_tests(self, product_id: str, task_queue: list) -> dict[str, Any]:
        code_dir = self.data_root / "code" / product_id
        if not code_dir.exists():
            return {"passed": False, "error": "code directory missing", "results": []}
        from core.generated_code_execution import GeneratedCodeIsolationRequired
        from core.isolated_worker import require_generated_code_execution, run_generated_batch, scratch_dir

        try:
            require_generated_code_execution()
        except GeneratedCodeIsolationRequired as exc:
            return _record_test_badge(code_dir, {
                "passed": False, "skipped": False, "error": "generated_code_isolation_required",
                "results": [{"command": "isolation_required", "exit_code": 126, "stderr": str(exc)}],
                "commands": [],
            })
        manifest: dict[str, Any] = {}
        manifest_path = code_dir / "code_manifest.json"
        if manifest_path.exists():
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            except Exception:
                logger.debug("Failed to parse code_manifest.json for %s", product_id, exc_info=True)
                manifest = {}
        test_commands = manifest.get("test_commands") or []
        if not isinstance(test_commands, list):
            test_commands = []
        test_commands = [c for c in test_commands if not _says_no_tests(c)]
        # Provenance decides whether each command is vetted below: the manifest is
        # LLM-authored (agents/dev.py writes code_data["test_commands"] verbatim),
        # while _infer_default_test_commands builds its argv itself and legitimately
        # needs `python -c "import py_compile; …"`.
        commands_from_manifest = bool(test_commands)
        results: list[dict[str, Any]] = []
        passed = True
        with scratch_dir(f"aifactory-{product_id}-") as td:
            workdir = Path(td) / "workspace"
            from core.code_discovery import copytree_ignore

            shutil.copytree(code_dir, workdir, dirs_exist_ok=True, ignore=copytree_ignore)
            if not test_commands:
                test_commands = self._infer_default_test_commands(workdir)
            if not test_commands:
                # SECURITY: no tests found → mark as skipped (not passed). Previously
                # returned {"passed": True} which let untested products through QA.
                return _record_test_badge(code_dir, {
                    "passed": False, "skipped": True,
                    "results": [{"command": "no_tests_found", "exit_code": 0}], "commands": [],
                })
            # Scrubbed: the product's own tests run here, and inheriting the worker's
            # environment handed them every publish token and provider key in .env
            # (see core/child_env.py). A relative sqlite URL keeps tests that expect
            # a database runnable inside the temp workdir instead of reaching for the
            # factory's live Postgres, which is what the inherited DATABASE_URL did.
            child_env = scrub_child_env(os.environ)
            child_env.setdefault("DATABASE_URL", "sqlite:///./runtime_test.db")
            child_env.setdefault("ENVIRONMENT", "test")
            # Tests in backend/ run from backend/ and import either `app…` (their folder) or
            # `backend.app…` (the product's root). The root has to be importable for the second kind.
            child_env["PYTHONPATH"] = str(workdir)
            child_env.update(_browser_for_tests())
            runnable: list[list[str]] = []
            folders: list[Path] = []
            pending: list[dict[str, Any]] = []
            for cmd in test_commands:
                if not isinstance(cmd, str) or not cmd.strip():
                    continue
                folder, rest = _split_test_folder(cmd)
                try:
                    argv = shlex.split(rest, posix=os.name != "nt")
                except ValueError as exc:
                    results.append({"command": cmd, "exit_code": -1, "stdout": "", "stderr": str(exc)})
                    passed = False
                    continue
                if not argv:
                    continue
                # SECURITY: `test_commands` reaches us from code_manifest.json, which
                # agents/dev.py writes straight from the developer agent's JSON. The
                # product brief that shapes that JSON arrives from an unauthenticated
                # POST /api/public/generate-landing, so argv[0] is attacker-reachable
                # and "run the project's test command" is an in-distribution request
                # no jailbreak filter will flag. shell=False stops metacharacter
                # injection but not `bash -c …`, `curl`, or `sh`. Only the runners the
                # trusted _infer_default_test_commands branch itself emits may run.
                rejected = _reject_test_command(argv) if commands_from_manifest else ""
                if folder and not rejected and not (workdir / folder).is_dir():
                    rejected = f"refused: there is no folder {folder!r} in the product"
                item = {"command": cmd, "exit_code": -1, "stdout": "", "stderr": rejected}
                if rejected:
                    item["rejected"] = True
                    passed = False
                else:
                    runnable.append(argv)
                    folders.append(workdir / folder)
                    pending.append(item)
                results.append(item)
            # One sandbox for the whole list: the commands share the working copy, and the
            # inferred list holds a syntax check per source file.
            npm_folders = [f for argv, f in zip(runnable, folders, strict=True) if Path(argv[0]).name in _NPM_RUNNERS]
            pytest_folders = [f for argv, f in zip(runnable, folders, strict=True)
                              if "pytest" in (Path(argv[0]).name, *argv[1:3])]
            if pytest_folders:
                packages, problem = _install_python_before_tests(pytest_folders[0], workdir=workdir, root=Path(td))
                if packages:
                    child_env["PYTHONPATH"] = f"{workdir}{os.pathsep}{packages}"
                if problem:
                    results.append(problem)
                    passed = False
            for problem in _install_before_tests(list(dict.fromkeys(npm_folders)), root=Path(td)):
                results.append(problem)
                passed = False
            try:
                outcomes = run_generated_batch(runnable, cwd=workdir, root=Path(td), env=child_env, timeout_each=120,
                                               folders=folders)
            except (subprocess.TimeoutExpired, OSError) as exc:
                outcomes = [subprocess.CompletedProcess(argv, -1, "", str(exc)) for argv in runnable]
            for item, done in zip(pending, outcomes, strict=True):
                item.update(exit_code=done.returncode, stdout=(done.stdout or "")[:4000],
                            stderr=(done.stderr or "")[:4000])
                if done.returncode != 0:
                    passed = False
        return _record_test_badge(code_dir, {"passed": passed, "results": results, "commands": test_commands})

    def _infer_default_test_commands(self, workdir: Path) -> list[str]:
        from core.code_discovery import iter_product_files

        commands: list[str] = []
        py_files = list(iter_product_files(workdir, "*.py"))
        js_files = list(iter_product_files(workdir, "*.js"))

        if py_files:
            for pyf in py_files:
                rel = pyf.relative_to(workdir)
                # SECURITY: pass filename via sys.argv instead of embedding in -c string.
                # A filename containing a single-quote would break the r'…' raw string
                # and allow arbitrary Python execution (code injection).
                commands.append(
                    f"{sys.executable} -c \"import py_compile; import sys; py_compile.compile(sys.argv[1], doraise=True)\" {shlex.quote(str(rel))}"
                )
            tests_dir = workdir / "tests"
            if tests_dir.is_dir():
                commands.append(f"{sys.executable} -m pytest tests -q --maxfail=1")
            else:
                product_tests = [
                    p for p in py_files
                    if p.name.startswith("test_") or p.name.endswith("_test.py")
                ]
                homes: dict[Path, list[str]] = {}
                for test_path in product_tests[:40]:
                    home = _test_home(test_path, workdir)
                    homes.setdefault(home, []).append(shlex.quote(str(test_path.relative_to(home))))
                for home, names in homes.items():
                    # SECURITY: -- before filename prevents arg injection when
                    # filename starts with "-" (e.g. pytest interpreting it as a flag).
                    # Options go in front: after -- pytest takes "-q" for a file name and exits with 4.
                    command = f"{sys.executable} -m pytest -q --maxfail=1 -- {' '.join(names)}"
                    placed = f"cd {home.relative_to(workdir)} && {command}"
                    commands.append(placed if home != workdir and _split_test_folder(placed)[0] else command)

        pkg_json = workdir / "package.json"
        if pkg_json.exists():
            try:
                pkg = json.loads(pkg_json.read_text(encoding="utf-8"))
            except Exception:
                logger.debug("Failed to parse package.json in %s", workdir, exc_info=True)
                pkg = {}
            scripts = pkg.get("scripts") if isinstance(pkg, dict) else {}
            test_script = scripts.get("test") if isinstance(scripts, dict) else None
            placeholder = isinstance(test_script, str) and "no test specified" in test_script.lower()
            if isinstance(test_script, str) and test_script.strip() and not placeholder:
                commands.append("npm run -s test -- --watch=false")
            elif js_files:
                for jsf in js_files[:25]:
                    rel = jsf.relative_to(workdir)
                    commands.append(f"node --check \"{rel}\"")

        return commands
