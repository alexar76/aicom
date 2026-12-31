"""A Pages workflow must upload a folder that will be there when the upload runs.

`aimarket-widget/.github/workflows/pages.yml` was split into a build and a deploy job on
2026-11-22. The step that made `_site` (mkdir, copy demo.html, widget.js, themes.css) was
lost in the split, so `actions/upload-pages-artifact` had nothing to pack and every run
after that failed at the upload. The file was valid YAML with pinned actions and narrow
permissions, so no other check here noticed.

The rule: the folder a workflow uploads is either tracked in that repository, or a `run`
step of the same job comes before the upload (something has to build it).
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = re.compile(r"(^|/)\.github/workflows/[^/]+\.ya?ml$")
UPLOAD = "actions/upload-pages-artifact"
# Recorded copies of other trees: not workflows anyone runs from here.
SKIP_PREFIXES = ("artifacts/", "docs/evidence/")


def _tracked() -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True)
    return [p for p in out.stdout.splitlines() if "/node_modules/" not in p]


TRACKED = _tracked()


def _uploads() -> list[tuple[str, str, str, int]]:
    """(workflow path, job name, uploaded folder, number of `run` steps before the upload)."""
    found: list[tuple[str, str, str, int]] = []
    for path in sorted(p for p in TRACKED if WORKFLOW_PATH.search(p)):
        if path.startswith(SKIP_PREFIXES):
            continue
        doc = yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))
        jobs = doc.get("jobs") if isinstance(doc, dict) else None
        for name, job in (jobs or {}).items():
            if not isinstance(job, dict):
                continue
            runs_before = 0
            for step in job.get("steps") or []:
                if not isinstance(step, dict):
                    continue
                if str(step.get("uses", "")).startswith(UPLOAD):
                    # The action's own default when `path` is not given.
                    folder = str((step.get("with") or {}).get("path", "_site/"))
                    found.append((path, name, folder, runs_before))
                elif step.get("run"):
                    runs_before += 1
    return found


UPLOADS = _uploads()


def _is_tracked_folder(workflow: str, folder: str) -> bool:
    repo_root = workflow.split(".github/workflows/")[0]
    prefix = (repo_root + folder.strip("/").removeprefix("./")).rstrip("/") + "/"
    return any(p.startswith(prefix) for p in TRACKED)


def test_there_are_pages_uploads_to_check():
    assert len(UPLOADS) >= 30, "few Pages workflows found — the guard would pass vacuously"


@pytest.mark.parametrize("workflow,job,folder,runs_before", UPLOADS,
                         ids=[f"{w}:{j}" for w, j, _, _ in UPLOADS])
def test_uploaded_folder_is_tracked_or_built_first(workflow, job, folder, runs_before):
    if _is_tracked_folder(workflow, folder):
        return
    assert runs_before > 0, (
        f"{workflow} job `{job}` uploads `{folder}`, which is not tracked in that repository, "
        "and no `run` step comes before the upload to build it: the upload has nothing to pack"
    )


def test_the_widget_demo_site_gets_every_file_the_page_loads():
    """demo.html loads widget.js, themes.css and fonts/fonts.css by relative path."""
    workflow = "aimarket-widget/.github/workflows/pages.yml"
    doc = yaml.safe_load((ROOT / workflow).read_text(encoding="utf-8"))
    script = "\n".join(str(s["run"]) for s in doc["jobs"]["build"]["steps"] if s.get("run"))
    html = (ROOT / "aimarket-widget" / "demo.html").read_text(encoding="utf-8")
    local = {m for m in re.findall(r'(?:src|href)="([^"#:]+)"', html) if not m.startswith("/")}
    assert {"widget.js", "themes.css", "fonts/fonts.css"} <= local
    for ref in sorted(local):
        top = ref.split("/")[0]
        assert re.search(rf"\b{re.escape(top)}\b", script), (
            f"demo.html loads `{ref}`, but the build step never copies `{top}` into _site"
        )
