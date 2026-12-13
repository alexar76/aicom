"""The Factory checkout must be separate from the live tree before it can clean files."""

import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / ".gitea/workflows/deploy.yml"
pytestmark = pytest.mark.skipif(not WORKFLOW.is_file(), reason="factory trim omits Gitea")


@pytest.fixture
def job():
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["deploy"]


def test_manual_deploy_also_requires_main(job):
    assert job.get("if") == "gitea.ref == 'refs/heads/main'"


def test_checkout_leaves_no_credentials(job):
    checkout = next(s for s in job["steps"] if s.get("uses", "").startswith("actions/checkout@"))
    assert checkout.get("with", {}).get("persist-credentials") is False


@pytest.mark.parametrize(
    "layout", ["separate", "alias", "alias-missing-env", "inside", "parent", "missing-env", "empty-env"]
)
def test_preflight_before_checkout(job, tmp_path, layout):
    guard = job["steps"][0]
    assert guard.get("id") == "preflight"
    assert job["env"]["ROOT"] == "${{ gitea.workspace }}"
    assert job["env"]["DEST"] not in guard["run"]
    dest = tmp_path / "runtime"
    dest.mkdir()
    root = tmp_path / "runtime-ci"
    if layout.startswith("alias"):
        root.symlink_to(dest, target_is_directory=True)
    elif layout == "inside":
        root = dest / "checkout"
    elif layout == "parent":
        root = tmp_path
    root.mkdir(exist_ok=True)
    env_file = dest / ".env"
    if not layout.endswith("missing-env"):
        env_file.write_text("" if layout == "empty-env" else "EXAMPLE=fixture\n")
    (root / ".env.example").write_text("EXAMPLE=placeholder\n")
    result = subprocess.run(
        ["bash", "-c", guard["run"]], cwd=root, capture_output=True, text=True,
        env={"ROOT": str(root), "DEST": str(dest), "PATH": "/usr/bin:/bin"},
    )
    assert (result.returncode == 0) == (layout == "separate"), result.stderr + result.stdout
    if layout.endswith("missing-env"):
        assert not env_file.exists()
    else:
        assert env_file.read_text() == ("" if layout == "empty-env" else "EXAMPLE=fixture\n")
