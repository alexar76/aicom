"""The pre-push hook: nothing goes from the monorepo to GitHub, everything else goes as before. No network is used:
a stand-in for ssh runs the receiving side on a local bare repository, whatever host the address names."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "scripts/git-hooks/pre-push"


@pytest.fixture
def box(tmp_path):
    bare, work, bin_ = tmp_path / "bare.git", tmp_path / "work", tmp_path / "bin"
    bin_.mkdir()
    fake = bin_ / "ssh"
    # `ssh -G alias` answers like ssh does for a Host entry; any other call is the connection itself.
    fake.write_text(f'''#!/bin/sh
if [ "$1" = -G ]; then shift; [ "$1" = -- ] && shift
  case $1 in gh-alias) echo "hostname github.com" ;; *) echo "hostname $1" ;; esac; exit 0; fi
exec git-receive-pack "{bare}"
''')
    fake.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_}:{subprocess.check_output(['git', '--exec-path'], text=True).strip()}:{os.environ['PATH']}",
           "GIT_SSH": str(fake), "GIT_SSH_VARIANT": "ssh", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
    env.pop("GIT_SSH_COMMAND", None)

    def git(*args, cwd=work):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.test", *args], cwd=cwd, env=env,
                              capture_output=True, text=True)

    git("init", "-q", "--bare", str(bare), cwd=tmp_path)
    git("init", "-q", "-b", "main", str(work), cwd=tmp_path)
    shutil.copy(HOOK, work / ".git/hooks/pre-push")
    assert git("commit", "-q", "--allow-empty", "-m", "x").returncode == 0
    return git, bare, tmp_path


def refs(git, bare):
    return git("for-each-ref", "--format=%(refname)", cwd=bare).stdout.split()


@pytest.mark.parametrize("url", ["git@github.com:alexar76/aicom.git", "ssh://git@github.com/alexar76/aicom.git",
                                 "ssh://git@ssh.github.com:443/alexar76/aicom.git", "git@GitHub.com:a/b.git", "gh-alias:a/b.git"])
@pytest.mark.parametrize("ref", ["HEAD:refs/heads/main", "HEAD:refs/heads/side", "HEAD:refs/tags/v1"])
def test_github_gets_nothing(box, url, ref):
    git, bare, _ = box
    done = git("push", url, ref)
    assert done.returncode != 0 and "STOPPED" in done.stderr
    assert refs(git, bare) == []


def test_a_worktree_is_covered_too(box):
    git, bare, tmp = box
    assert git("worktree", "add", "-q", str(tmp / "side")).returncode == 0
    assert "STOPPED" in git("push", "git@github.com:a/b.git", "HEAD:refs/heads/side", cwd=tmp / "side").stderr
    assert refs(git, bare) == []


@pytest.mark.parametrize("url", ["ssh://gitea2/alexar76/aicom.git", "git@gitea.example:a/github.com.git", "LOCAL"])
def test_other_places_work_as_before(box, url):
    git, bare, _ = box
    done = git("push", str(bare) if url == "LOCAL" else url, "HEAD:refs/heads/main")
    assert done.returncode == 0, done.stderr
    assert refs(git, bare) == ["refs/heads/main"]


def test_a_publish_clone_does_not_inherit_the_hook(box):
    git, bare, tmp = box
    assert git("clone", "-q", str(tmp / "work"), str(tmp / "publish"), cwd=tmp).returncode == 0
    assert git("push", "git@github.com:a/b.git", "HEAD:refs/heads/main", cwd=tmp / "publish").returncode == 0
    assert refs(git, bare) == ["refs/heads/main"]


@pytest.mark.parametrize("url,code", [("https://github.com/a/b.git", 1), ("https://token@github.com/a/b.git", 1),
                                      ("https://user:pw@GITHUB.com:443/a/b", 1), ("https://gitea.example/github.com/b.git", 0),
                                      ("https://notgithub.com/a/b.git", 0)])
def test_https_addresses(url, code):
    done = subprocess.run([str(HOOK), "gh", url], input="", capture_output=True, text=True)
    assert done.returncode == code
    assert "token" not in done.stderr and "pw" not in done.stderr
