"""Constrain transitive dependencies in pip builds that do not read uv.lock."""
from __future__ import annotations

import shlex
import tomllib
from pathlib import Path

import pytest
from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[1]


def test_factory_images_exclude_affected_telemetry_and_orjson():
    inputs = (ROOT / "requirements.txt").read_text().splitlines()
    recipe = (ROOT / "Dockerfile.remediation-fix").read_text()
    for lines in (inputs, recipe.split('"')):
        pins = [Requirement(line) for line in lines if line.startswith(("opentelemetry-api", "orjson"))]
        assert [pin.name for pin in pins] == ["opentelemetry-api"]
        assert "1.45.1" not in pins[0].specifier
        assert "1.45.2" in pins[0].specifier


@pytest.mark.parametrize("recipe,source,in_image,project", [
    ("helios/Dockerfile", "helios", "constraints.txt", "."),
    ("hestia/Dockerfile", "hestia", "constraints.txt", ".[postgres,pqc,wasm]"),
    ("oracles/oracles/chronos/Dockerfile", "oracles/core", "/app/core/constraints.txt", "/app/chronos"),
    ("oracles/oracles/oracle-family/Dockerfile", "oracles/core", "/app/core/constraints.txt", "/app/oracle-family"),
    ("symmartys/Dockerfile", "oracles/core", "/app/core/constraints.txt", "/app/symmartys"),
    ("symmartys/Dockerfile.standalone", "oracles/core", "/app/oracle-core/constraints.txt", "."),
])
def test_image_resolver_excludes_affected_versions(recipe, source, in_image, project):
    dockerfile = ROOT / recipe
    if not dockerfile.is_file():
        pytest.skip(f"{recipe} absent (trimmed tree)")
    text = dockerfile.read_text().replace("\\\n", " ")
    commands = [shlex.split(part) for line in text.splitlines() if line.startswith("RUN pip install ")
                for part in line.removeprefix("RUN ").split("&&") if part.strip().startswith("pip install ")]
    (install,) = (cmd for cmd in commands if project in cmd)
    assert "--constraint" in install
    assert install[install.index("--constraint") + 1] == in_image
    copies = [line.split() for line in text.splitlines() if line.startswith("COPY ")]
    if in_image == "constraints.txt":
        assert any(in_image in copy[1:-1] and copy[-1] == "./" for copy in copies)
    else:
        assert any(copy[-1] == str(Path(in_image).parent) for copy in copies)

    if source in {"hestia", "oracles/core"}:
        # A build from these source archives must have the same resolver input.
        metadata = tomllib.loads((ROOT / source / "pyproject.toml").read_text())
        assert "/constraints.txt" in metadata["tool"]["hatch"]["build"]["targets"]["sdist"]["include"]

    requirements = [Requirement(line) for line in (ROOT / source / "constraints.txt").read_text().splitlines()
                    if line and not line.startswith("#")]
    limits = {r.name: r.specifier for r in requirements}
    assert all(r.marker is None and not r.extras for r in requirements)
    assert "1.45.1" not in limits["opentelemetry-api"]
    assert "1.45.2" in limits["opentelemetry-api"]
    if source == "helios":
        assert "4.0.0" not in limits["oauthlib"]
        assert "4.0.1" in limits["oauthlib"]
    else:
        assert "oauthlib" not in limits

    lock = dockerfile.parent / "uv.lock"
    if lock.is_file():
        for pkg in tomllib.loads(lock.read_text())["package"]:
            if pkg["name"] in limits:
                assert pkg["version"] in limits[pkg["name"]]
