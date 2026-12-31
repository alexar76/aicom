"""Trusted-publishing workflows stay OIDC-only and name the claims the owner pastes."""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _load(rel: str) -> dict:
    doc = yaml.safe_load((ROOT / rel).read_text(encoding="utf-8"))
    assert isinstance(doc, dict)
    return doc


def test_histor_publisher_claims_stay_pypi_environment():
    text = (ROOT / "histor/.github/workflows/publish-pypi.yml").read_text(encoding="utf-8")
    assert "environment: pypi" in text
    assert "repository histor" in text
    doc = _load("histor/.github/workflows/publish-pypi.yml")
    assert doc["jobs"]["publish"]["environment"] == "pypi"
    assert doc["jobs"]["publish"]["permissions"]["id-token"] == "write"


def test_sdk_release_uses_oidc_without_registry_secrets():
    text = (ROOT / "aimarket-sdks/.github/workflows/release.yml").read_text(encoding="utf-8")
    assert "CARGO_REGISTRY_TOKEN: ${{ secrets." not in text
    assert "PUB_CREDENTIALS" not in text
    assert "crates-io-auth-action@" in text
    assert "dart pub publish --force" in text
    doc = _load("aimarket-sdks/.github/workflows/release.yml")
    assert doc["jobs"]["crates"]["environment"] == "release"
    assert doc["jobs"]["pub_dev"]["environment"] == "release"
    assert doc["jobs"]["pub_dev"]["if"] == "startsWith(github.ref, 'refs/tags/')"
    assert doc["jobs"]["crates"]["if"] == "startsWith(github.ref, 'refs/tags/')"


def test_plugins_pypi_workflow_covers_published_plugins_and_is_mirrored():
    text = (ROOT / "plugins/.github/workflows/publish-pypi.yml").read_text(encoding="utf-8")
    for plugin in (
        "aimarket-tee",
        "aimarket-zk",
        "aimarket-provenance",
        "aimarket-streaming",
    ):
        assert plugin in text
    assert "skip-existing: true" in text
    mirror = (ROOT / "scripts/mirror_satellites.sh").read_text(encoding="utf-8")
    assert "plugins/.github/workflows/publish-pypi.yml" in mirror
    assert "$src/.github/workflows/publish-pypi.yml" in mirror
    # Platon export excludes .github and writes ci.yml itself; the PyPI
    # workflow must still be copied or Trusted Publishing never reaches GitHub.
    platon_export = mirror.split("export_platon()", 1)[1].split("export_lottery()", 1)[0]
    assert 'publish-pypi.yml' in platon_export


def test_factory_copies_pypi_trusted_publishing_workflow():
    factory = (ROOT / ".github/workflows/factory/publish-pypi.yml").read_text(encoding="utf-8")
    assert "awr" in factory and "aimarket-hestia-agents" in factory
    script = (ROOT / "scripts/publish_aicom_factory.sh").read_text(encoding="utf-8")
    assert "publish-pypi.yml:publish-pypi.yml" in script


def test_new_pypi_workflows_use_release_environment_and_oidc():
    paths = [
        "aimarket-bridges/.github/workflows/publish-pypi.yml",
        "hestia/.github/workflows/publish-pypi.yml",
        "platon/.github/workflows/publish-pypi.yml",
        "oracles/.github/workflows/publish-pypi.yml",
        "gaia/.github/workflows/publish-pypi.yml",
        "create-aimarket-agent/.github/workflows/publish-pypi.yml",
    ]
    for rel in paths:
        doc = _load(rel)
        publish = doc["jobs"]["publish"]
        assert publish["environment"] == "release", rel
        assert publish["permissions"]["id-token"] == "write", rel
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "secrets.PYPI" not in text
        assert "password:" not in text
