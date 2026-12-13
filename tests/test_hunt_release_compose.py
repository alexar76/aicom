"""Verify the resolved Signal Hunt release, including a host edge with its own build."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "signal-hunt"

# The trimmed GitHub factory tree does not carry the signal-hunt satellite.
pytestmark = pytest.mark.skipif(not ROOT.is_dir(), reason="signal-hunt satellite not present in this tree")


def test_hunt_release_overrides_host_build_and_preserves_every_other_setting(tmp_path):
    if not shutil.which("docker") or subprocess.run(["docker", "compose", "version"], capture_output=True).returncode:
        pytest.skip("requires Docker Compose, no daemon needed")

    host = tmp_path / "host.yml"
    host.write_text("services:\n  hub:\n    build: .\n    image: local:previous\n")
    args = [
        "docker",
        "compose",
        "--env-file",
        ".env.example",
        "--profile",
        "*",
        "-f",
        "docker-compose.yml",
        "-f",
        "docker-compose.nginx-edge.yml",
        "-f",
        str(host),
    ]

    def config(*extra, **options):
        return subprocess.run(
            [*args, *extra, "config", "--format", "json"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            env={"PATH": os.environ["PATH"], **options},
        )

    release = ("-f", "docker-compose.hub-release.yml")
    missing = config(*release)
    assert missing.returncode and "SIGNAL_HUNT_RELEASE_IMAGE" in missing.stderr
    before = config()
    before.check_returncode()
    expected = json.loads(before.stdout)
    hub = expected["services"]["hub"]
    assert hub.pop("build")
    hub.update(image="local:verified", pull_policy="never")
    resolved = config(*release, SIGNAL_HUNT_RELEASE_IMAGE="local:verified")
    resolved.check_returncode()
    assert json.loads(resolved.stdout) == expected


@pytest.mark.parametrize(("count", "expected"), [(0, 42), (1, 42), (2, 1), ("error", 43)])
def test_deploy_refuses_duplicate_hubs_before_compose_up(tmp_path, count, expected):
    stub = tmp_path / "docker"
    stub.write_text(
        """#!/bin/sh
case "$*" in
  'compose version') exit 0 ;;
  'compose --env-file .env ps --all --quiet hub')
    case "$COUNT" in
      error) exit 43 ;;
      2) echo stopped ;;
    esac
    if [ "$COUNT" != 0 ]; then echo running; fi
    exit 0 ;;
  'compose --env-file .env up '*)
    touch called-up
    exit 42 ;;
  *) exit 44 ;;
esac
"""
    )
    stub.chmod(0o700)
    (tmp_path / ".env").write_text(
        "SIGNAL_HUNT_DOMAIN=hunt.example.com\n"
        f"AIMARKET_ADMIN_TOKEN={'a' * 64}\n"
        f"POSTGRES_PASSWORD={'b' * 64}\n"
        "AIMARKET_SEED_PUBKEYS=test\n"
        "COMPOSE_FILE=docker-compose.yml:docker-compose.nginx-edge.yml\n"
    )
    result = subprocess.run(
        ["bash", str(ROOT / "scripts/deploy.sh")],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        env={"PATH": f"{tmp_path}:/usr/bin:/bin", "SIGNAL_HUNT_ENV_FILE": ".env", "COUNT": str(count)},
    )
    assert result.returncode == expected
    assert (tmp_path / "called-up").exists() == (expected == 42)
    if count == 2:
        assert "multiple Hub containers" in result.stderr
