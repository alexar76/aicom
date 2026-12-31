"""MERGE_PRS in scripts/mirror_satellites.sh: an outside pull request whose content the monorepo carries is recorded
as merged on the live satellite, so its commits keep their author and GitHub marks it merged, and the push stays a
fast-forward. Run against throwaway git repositories standing in for the satellite and its pull request ref."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MIRROR = "Aleksandr Artamokhov", "86793359+alexar76@users.noreply.github.com"
OUTSIDE = "Staford Titus Selvaraj", "33339963+stafordtituss@users.noreply.github.com"
SYNC = "chore(satellite): sync warden from aicom monorepo"


def git(cwd: Path, *args: str, author: tuple[str, str] = MIRROR) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": author[0], "GIT_AUTHOR_EMAIL": author[1],
           "GIT_COMMITTER_NAME": MIRROR[0], "GIT_COMMITTER_EMAIL": MIRROR[1], "GIT_CONFIG_GLOBAL": os.devnull}
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout.strip()


FUNCTION = "".join(subprocess.run(["sed", "-n", f"/^{name}()/,/^}}/p", str(ROOT / "scripts/mirror_satellites.sh")],
                                  check=True, capture_output=True, text=True).stdout
                   for name in ("_merge_prs_list", "_merge_listed_prs"))


def merge_prs(clone: Path, merge_prs: str | None, mode: str = "live", root: Path | None = None) -> subprocess.CompletedProcess:
    script = f'git_auth() {{ git "$@"; }}\nBRANCH=main\n{FUNCTION}\n_merge_listed_prs warden warden "$1"'
    env = {k: v for k, v in os.environ.items() if k != "MERGE_PRS"}
    if merge_prs is not None:
        env["MERGE_PRS"] = merge_prs
    env["ROOT"] = str(root or ROOT)
    env |= {"GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_AUTHOR_NAME": MIRROR[0], "GIT_AUTHOR_EMAIL": MIRROR[1],
           "GIT_COMMITTER_NAME": MIRROR[0], "GIT_COMMITTER_EMAIL": MIRROR[1]}
    return subprocess.run(["bash", "-c", script, "_", mode], cwd=clone, env=env, capture_output=True, text=True)


def test_the_standard_run_reads_the_list_from_the_file(satellite, tmp_path):
    """No MERGE_PRS variable: scripts/satellite-merge-prs.txt decides, comments and blank lines ignored."""
    clone, pr_head = satellite
    root = tmp_path / "root"
    (root / "scripts").mkdir(parents=True)
    (root / "scripts/satellite-merge-prs.txt").write_text("# pending outside PRs\n\nhub:3\nwarden:16  # Staford\n")
    for name in ("sanitize_git_commit_meta.py", "rewrite_pr_agent_trailers.py"):
        (root / "scripts" / name).write_text((ROOT / "scripts" / name).read_text())
    export_monorepo(clone)
    run = merge_prs(clone, None, root=root)
    assert run.returncode == 0, run.stderr
    assert git(clone, "log", "-1", "--format=%P").split()[1] == pr_head
    shipped = (ROOT / "scripts/satellite-merge-prs.txt").read_text()
    assert "warden:16" in [line.split("#")[0].strip() for line in shipped.splitlines()]


@pytest.fixture()
def satellite(tmp_path: Path) -> tuple[Path, str]:
    """A satellite whose tip is a sync commit, and pull request #16 by an outside author; returns a fresh clone."""
    origin, work, clone = tmp_path / "o.git", tmp_path / "work", tmp_path / "clone"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    git(tmp_path, "clone", "-q", str(origin), str(work))
    (work / "CHANGELOG.md").write_text("a\n")
    (work / "wrap.ts").write_text("x\n")
    git(work, "add", "-A")
    git(work, "commit", "-qm", SYNC)
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-qb", "pr")
    (work / "wrap.ts").write_text("x\nrecord\n")
    (work / "call-record.ts").write_text("new\n")
    git(work, "add", "-A")
    git(work, "commit", "-qm", "feat(wrap): call records", author=OUTSIDE)
    git(work, "push", "-q", "origin", "pr:refs/pull/16/head")
    git(tmp_path, "clone", "-q", str(origin), str(clone))
    return clone, git(work, "rev-parse", "HEAD")


def export_monorepo(clone: Path) -> None:
    (clone / "CHANGELOG.md").write_text("a\nentry\n")
    (clone / "wrap.ts").write_text("x\nrecord\n")
    (clone / "call-record.ts").write_text("new\n")


def test_records_the_pull_request_as_merged_and_keeps_its_author(satellite):
    clone, pr_head = satellite
    tip = git(clone, "rev-parse", "HEAD")
    export_monorepo(clone)
    run = merge_prs(clone, "warden:16")
    assert run.returncode == 0, run.stderr
    assert OUTSIDE[0] in run.stdout
    assert git(clone, "log", "-1", "--format=%P").split() == [tip, pr_head]
    assert git(clone, "rev-parse", "HEAD^{tree}") == git(clone, "rev-parse", f"{tip}^{{tree}}")  # content comes next
    git(clone, "add", "-A")
    git(clone, "commit", "-qm", SYNC)
    assert git(clone, "log", "-1", "--format=%an", pr_head) == OUTSIDE[0]
    git(clone, "merge-base", "--is-ancestor", pr_head, "HEAD")  # what GitHub needs to mark the PR merged
    git(clone, "push", "-q", "origin", "HEAD:main")  # a fast-forward: no force
    assert (clone / "call-record.ts").read_text() == "new\n"


def test_refuses_when_the_export_lacks_the_pull_requests_changes(satellite):
    clone, _ = satellite
    tip = git(clone, "rev-parse", "HEAD")
    (clone / "CHANGELOG.md").write_text("a\nentry\n")
    run = merge_prs(clone, "warden:16")
    assert run.returncode == 1
    assert "call-record.ts wrap.ts" in run.stderr
    assert git(clone, "rev-parse", "HEAD") == tip


def test_a_pull_request_already_in_the_history_is_left_alone(satellite):
    clone, _ = satellite
    export_monorepo(clone)
    assert merge_prs(clone, "warden:16").returncode == 0
    git(clone, "add", "-A")
    git(clone, "commit", "-qm", SYNC)
    head = git(clone, "rev-parse", "HEAD")
    run = merge_prs(clone, "warden:16")
    assert run.returncode == 0 and "already in the branch history" in run.stdout
    assert git(clone, "rev-parse", "HEAD") == head


def test_agent_trailers_are_cut_and_the_human_author_stays(satellite):
    clone, pr_head = satellite
    git(clone, "fetch", "-q", "origin", "refs/pull/16/head")
    git(clone, "checkout", "-q", "--detach", pr_head)
    message = (
        "feat(wrap): call records\n\n"
        "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>\n"
        "Co-Authored-By: Staford Titus Selvaraj <33339963+stafordtituss@users.noreply.github.com>\n"
        "Signed-off-by: Staford Titus Selvaraj <33339963+stafordtituss@users.noreply.github.com>\n"
    )
    git(clone, "commit", "--amend", "-qm", message, author=OUTSIDE)
    rewritten_source = git(clone, "rev-parse", "HEAD")
    git(clone, "push", "-q", "--force", "origin", f"{rewritten_source}:refs/pull/16/head")
    git(clone, "checkout", "-q", "main")
    export_monorepo(clone)
    run = merge_prs(clone, "warden:16")
    assert run.returncode == 0, run.stderr
    recorded = git(clone, "log", "-1", "--format=%P").split()[1]
    assert recorded != rewritten_source
    body = git(clone, "log", "-1", "--format=%B", recorded)
    assert "Claude" not in body and "anthropic.com" not in body
    assert "Co-Authored-By: Staford Titus Selvaraj" in body
    assert "Signed-off-by: Staford Titus Selvaraj" in body
    assert git(clone, "log", "-1", "--format=%an", recorded) == OUTSIDE[0]
    git(clone, "merge-base", "--is-ancestor", recorded, "HEAD")
    git(clone, "add", "-A")
    git(clone, "commit", "-qm", SYNC)
    git(clone, "push", "-q", "origin", "HEAD:main")


def test_entries_for_other_satellites_bad_entries_and_mirror_mode(satellite, tmp_path):
    clone, _ = satellite
    tip = git(clone, "rev-parse", "HEAD")
    assert merge_prs(clone, "hub:3").returncode == 0
    assert merge_prs(clone, "warden:x").returncode == 1
    assert merge_prs(clone, "warden:16", mode="mirror").returncode == 1
    assert merge_prs(clone, "", root=tmp_path / "no-list").returncode == 0
    assert git(clone, "rev-parse", "HEAD") == tip
