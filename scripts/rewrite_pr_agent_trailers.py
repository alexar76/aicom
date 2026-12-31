#!/usr/bin/env python3
"""Rewrite outside pull-request commits so agent trailers do not reach the mirror.

MERGE_PRS records the pull request on the satellite before the sync commit. The
original GitHub commit stays on the pull request. The satellite gets copies whose
messages have passed ``sanitize_git_commit_meta.py --agents-only``: Claude,
Cursor, Copilot and the other blocked agent identities are removed, and the
human author, dates, tree and a human Signed-off-by stay.

Prints the rewritten head SHA. A commit whose message and parents are already
clean keeps its SHA. Run from the satellite clone.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SANITIZER = Path(__file__).resolve().parent / "sanitize_git_commit_meta.py"


def git(*args: str, env: dict[str, str] | None = None, input_text: str | None = None) -> str:
    run_env = os.environ.copy()
    if env:
        run_env.update(env)
    return subprocess.check_output(
        ["git", *args], text=True, env=run_env, input=input_text
    ).strip()


def sanitize(message: str) -> str:
    return subprocess.check_output(
        [sys.executable, str(SANITIZER), "--agents-only"],
        input=message,
        text=True,
    )


def commit_meta(sha: str) -> dict[str, str]:
    raw = subprocess.check_output(
        ["git", "log", "-1", "--format=%an%x00%ae%x00%ad%x00%cn%x00%ce%x00%cd%x00%T%x00%B", "--date=raw", sha],
        text=True,
    )
    name, email, author_date, cname, cemail, committer_date, tree, message = raw.split("\x00", 7)
    return {
        "name": name,
        "email": email,
        "author_date": author_date,
        "cname": cname,
        "cemail": cemail,
        "committer_date": committer_date,
        "tree": tree,
        "message": message,
    }


def rewrite(base: str, head: str) -> str:
    mapped: dict[str, str] = {}
    commits = git("rev-list", "--reverse", "--topo-order", f"{base}..{head}").split()
    for sha in commits:
        parents = git("rev-list", "--parents", "-n", "1", sha).split()[1:]
        new_parents = [mapped.get(parent, parent) for parent in parents]
        meta = commit_meta(sha)
        clean = sanitize(meta["message"])
        if not clean.strip():
            raise SystemExit(f"sanitized message is empty for {sha}")
        same_message = meta["message"].replace("\r\n", "\n").rstrip("\n") == clean.replace("\r\n", "\n").rstrip("\n")
        if same_message and new_parents == parents:
            mapped[sha] = sha
            continue
        env = {
            "GIT_AUTHOR_NAME": meta["name"],
            "GIT_AUTHOR_EMAIL": meta["email"],
            "GIT_AUTHOR_DATE": meta["author_date"],
            "GIT_COMMITTER_NAME": meta["cname"],
            "GIT_COMMITTER_EMAIL": meta["cemail"],
            "GIT_COMMITTER_DATE": meta["committer_date"],
        }
        args = ["commit-tree", meta["tree"]]
        for parent in new_parents:
            args.extend(["-p", parent])
        mapped[sha] = git(*args, env=env, input_text=clean)
    return mapped.get(head, head)


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: rewrite_pr_agent_trailers.py BASE HEAD", file=sys.stderr)
        return 2
    print(rewrite(argv[1], argv[2]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
