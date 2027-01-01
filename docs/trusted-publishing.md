# Trusted publishing (crates.io, pub.dev, PyPI)

OIDC publish for alexar76 packages. No long-lived registry tokens in GitHub
secrets. Registry-side Trusted Publisher / Automated publishing still has to
be saved while the owner is logged in.

GitHub OIDC runs on the **published** repository (satellite or trimmed factory
`alexar76/aicom`), never on the Gitea monorepo.

## What is already trusted

| Registry | Package | Evidence (2026-12-31) |
|----------|---------|------------------------|
| PyPI | `aimarket-histor` | PEP 740 provenance: GitHub `alexar76/histor`, workflow `publish-pypi.yml`, environment `pypi` |

Every other package on these three registries was last uploaded without
provenance (API token / local twine, cargo, or pub). Workflows for several
PyPI projects already requested OIDC; the matching publisher records still
have to be saved on PyPI.

## Claims to paste

Use these exact values. A mismatch (especially a blank environment while the
workflow sets `environment: release`) makes the upload fail.

### crates.io — `aimarket-agent`

Log in as crate owner `alexar76` (verified email + linked GitHub account).
Legacy cargo tokens cannot create this config.

1. https://crates.io/crates/aimarket-agent/settings
2. **Trusted Publishing** → **Add** → GitHub
3. Fill:

| Field | Value |
|-------|--------|
| Repository owner | `alexar76` |
| Repository name | `aimarket-sdks` |
| Workflow filename | `release.yml` |
| Environment | `release` |

The crate must already exist (it does: 0.3.0). First publish of a new crate
still needs a token.

### pub.dev — `aimarket_agent`

Log in as an uploader of the package.

1. https://pub.dev/packages/aimarket_agent/admin
2. **Automated publishing** → **Enable publishing from GitHub Actions**
3. Fill:

| Field | Value |
|-------|--------|
| Repository | `alexar76/aimarket-sdks` |
| Tag pattern | `v{{version}}` |

Optional hardening: **Require GitHub Actions environment** → `release`.
pub.dev accepts only workflow runs triggered by a matching git tag.

The first version of a new package still has to be published with
`dart pub publish`. `aimarket_agent` is already on pub.dev (0.3.0).

### PyPI — GitHub Actions publisher

For an existing project: project → **Publishing** → **Add a new publisher** →
GitHub.

For a name that is not on PyPI yet: account → **Publishing** → pending
publisher (creates the project on first successful upload).

| Field | Value |
|-------|--------|
| Owner | `alexar76` |
| Workflow | see table below |
| Environment | `pypi` for HISTOR; `release` for every other project in this setup |

## Package inventory

Tree versions are the monorepo on 2026-12-31. Registry versions are live.

### crates.io

| Package | Tree | Registry | GitHub repo | Workflow | Current upload |
|---------|------|----------|-------------|----------|----------------|
| `aimarket-agent` | 0.5.1 | 0.3.0 | `alexar76/aimarket-sdks` | `release.yml` | token (no trustpub_data) |

Other `Cargo.toml` files in the monorepo are `publish = false`, vendored, or
not our crates (`histor` and `warden` on crates.io belong to other owners).

### pub.dev

| Package | Tree | Registry | GitHub repo | Workflow | Current upload |
|---------|------|----------|-------------|----------|----------------|
| `aimarket_agent` | 0.5.1 | 0.3.0 | `alexar76/aimarket-sdks` | `release.yml` | token / interactive |

Desktop Flutter apps set `publish_to: none`.

### PyPI

HISTOR is the only project whose latest files carry GitHub OIDC provenance.

| Package | Tree | PyPI | GitHub repo | Workflow | Environment |
|---------|------|------|-------------|----------|-------------|
| `aimarket-histor` | 0.14.38 | 0.14.33 | `histor` | `publish-pypi.yml` | `pypi` |
| `aimarket-agent` | 2.6.3 | 2.6.3 | `aimarket-agent` | `publish-pypi.yml` | `release` |
| `aimarket-hub` | 3.30.1 | 3.29.5 | `aimarket-hub` | `publish-pypi.yml` | `release` |
| `aimarket-mcp` | 0.7.2 | 0.7.2 | `aimarket-mcp` | `publish-pypi.yml` | `release` |
| `aimarket-metis` | 0.3.0 | 0.3.0 | `metis` | `publish-pypi.yml` | `release` |
| `helios-broadcast` | 0.3.0 | 0.2.2 | `helios` | `publish-pypi.yml` | `release` |
| `aimarket-oracle-gateway` | 0.4.0 | 0.4.0 | `aimarket-oracle-gateway` | `publish-pypi.yml` | `release` |
| `aimarket-tee` | 3.0.0 | 3.0.0 | `aimarket-plugins` | `publish-pypi.yml` | `release` |
| `aimarket-channels` | 2.0.1 | 2.0.1 | `aimarket-plugins` | `publish-pypi.yml` | `release` |
| `aimarket-reputation` | 2.0.2 | 2.0.1 | `aimarket-plugins` | `publish-pypi.yml` | `release` |
| `aimarket-safety` | 2.0.1 | 2.0.1 | `aimarket-plugins` | `publish-pypi.yml` | `release` |
| `aimarket-mcp-packager` | 2.2.0 | 2.2.0 | `aimarket-plugins` | `publish-pypi.yml` | `release` |
| `aimarket-zk` | 2.1.2 | 2.1.2 | `aimarket-plugins` | `publish-pypi.yml` | `release` |
| `aimarket-auction` | 2.0.1 | 2.0.1 | `aimarket-plugins` | `publish-pypi.yml` | `release` |
| `aimarket-data-cap` | 3.0.0 | 3.0.0 | `aimarket-plugins` | `publish-pypi.yml` | `release` |
| `aimarket-dataset` | 2.0.0 | 2.0.0 | `aimarket-plugins` | `publish-pypi.yml` | `release` |
| `aimarket-nft` | 2.0.0 | 2.0.0 | `aimarket-plugins` | `publish-pypi.yml` | `release` |
| `aimarket-orchestrator` | 2.0.0 | 2.0.0 | `aimarket-plugins` | `publish-pypi.yml` | `release` |
| `aimarket-personas` | 2.0.0 | 2.0.0 | `aimarket-plugins` | `publish-pypi.yml` | `release` |
| `aimarket-promo` | 2.0.0 | 2.0.0 | `aimarket-plugins` | `publish-pypi.yml` | `release` |
| `aimarket-provenance` | 2.3.2 | 2.3.2 | `aimarket-plugins` | `publish-pypi.yml` | `release` |
| `aimarket-streaming` | 2.0.1 | 2.0.1 | `aimarket-plugins` | `publish-pypi.yml` | `release` |
| `aimarket-bridges` | 0.2.3 | 0.2.1 | `aimarket-bridges` | `publish-pypi.yml` | `release` |
| `aimarket-hestia` | 0.3.1 | 0.3.1 | `hestia` | `publish-pypi.yml` | `release` |
| `aimarket-atlas` | 0.5.4 | 0.5.4 | `atlas` | `publish-pypi.yml` | `release` |
| `aimarket-gaia-gateway` | 0.6.2 | 0.6.2 | `gaia` | `publish-pypi.yml` | `release` |
| `aimarket-momus` | 0.2.3 | 0.2.3 | `momus` | `publish-pypi.yml` | `release` |
| `aimarket-logos` | 0.2.3 | 0.2.3 | `logos` | `publish-pypi.yml` | `release` |
| `aimarket-signal-hunt` | 0.1.2 | 0.1.2 | `signal-hunt` | `publish-pypi.yml` | `release` |
| `aimarket-treasury` | 0.1.6 | 0.1.6 | `treasury` | `publish-pypi.yml` | `release` |
| `aimarket-symmartys` | 0.6.4 | 0.6.4 | `symmartys` | `publish-pypi.yml` | `release` |
| `skopos-fleet` | 0.4.0 | 0.3.0 | `skopos` | `publish-pypi.yml` | `release` |
| `create-aimarket-agent` | 0.1.3 | 0.1.2 | `create-aimarket-agent` | `publish-pypi.yml` | `release` |
| `aimarket-platon` | 0.1.8 | 0.1.7 | `platon` | `publish-pypi.yml` | `release` |
| `aimarket-oracle-core` | 0.6.5 | 0.6.5 | `oracles` | `publish-pypi.yml` | `release` |
| `aimarket-oracle-ablation` | 0.1.0 | 0.1.0 | `oracles` | `publish-pypi.yml` | `release` |
| `aimarket-oracle-aestus` | 0.1.0 | 0.1.0 | `oracles` | `publish-pypi.yml` | `release` |
| `aimarket-oracle-betti` | 0.1.0 | 0.1.0 | `oracles` | `publish-pypi.yml` | `release` |
| `aimarket-oracle-chronos` | 0.1.0 | 0.1.0 | `oracles` | `publish-pypi.yml` | `release` |
| `aimarket-oracle-colony` | 0.1.0 | 0.1.0 | `oracles` | `publish-pypi.yml` | `release` |
| `aimarket-oracle-fermat` | 0.1.0 | 0.1.0 | `oracles` | `publish-pypi.yml` | `release` |
| `aimarket-oracle-fourier` | 0.1.0 | 0.1.0 | `oracles` | `publish-pypi.yml` | `release` |
| `aimarket-oracle-gauss` | 0.1.0 | 0.1.0 | `oracles` | `publish-pypi.yml` | `release` |
| `aimarket-oracle-kantor` | 0.1.0 | 0.1.0 | `oracles` | `publish-pypi.yml` | `release` |
| `aimarket-oracle-landauer` | 0.1.0 | 0.1.0 | `oracles` | `publish-pypi.yml` | `release` |
| `aimarket-oracle-lattice` | 0.1.0 | 0.1.0 | `oracles` | `publish-pypi.yml` | `release` |
| `aimarket-oracle-lumen` | 0.1.0 | 0.1.0 | `oracles` | `publish-pypi.yml` | `release` |
| `aimarket-oracle-sortes` | 0.1.2 | 0.1.2 | `oracles` | `publish-pypi.yml` | `release` |
| `awr` | 2.0.2 | 2.0.1 | `aicom` (factory) | `publish-pypi.yml` | `release` |
| `awr-emitter` | 2.0.0 | 2.0.0 | `aicom` (factory) | `publish-pypi.yml` | `release` |
| `aimarket-hestia-agents` | 0.2.1 | 0.2.1 | `aicom` (factory) | `publish-pypi.yml` | `release` |

Oracle packages not on PyPI yet (`turing`, `murmuration`, `percola`,
`oracle-family`, oracle `platon`) are left out until a first upload exists
or a pending publisher is added on purpose.

## Held back

| Package | Why |
|---------|-----|
| `attested-memory` | On PyPI, but `attested/` stays Gitea-only (`github_published: false`). GitHub OIDC cannot be configured until that flag is flipped. |
| `aimarket-themis`, `aimarket-basanos` | `Private :: Do Not Upload` |
| `ai-service-mesh` | Listed in the satellite map, not on PyPI |
| courses, cite-desks, independent/, pingblip/, pantheon/ | Not published to these registries, or GitHub publish is forbidden |

## How a release is triggered

- HISTOR: push tag `vX.Y.Z` matching `pyproject.toml`.
- Most satellites: GitHub Release whose tag starts with `v`, or **workflow_dispatch**.
- New single-package satellites without an existing Release workflow: tag `vX.Y.Z` matching the project version, or **workflow_dispatch**.
- `alexar76/oracles` and factory `alexar76/aicom`: **workflow_dispatch**, pick the package. Family versions are not lock-stepped.
- `alexar76/aimarket-plugins`: `v*` GitHub Release (freshness `sync-*` releases are ignored) or **workflow_dispatch** for one plugin. `skip-existing` is on.
- SDKs: tag `vX.Y.Z` on `alexar76/aimarket-sdks`. pub.dev and crates.io jobs run only on tags.

Do not yank or republish an existing version to test the handshake. After the
publisher is saved, the next real version bump is the live check. A
**workflow_dispatch** of the current version fails at upload if that version
is already on the registry; that failure still shows whether OIDC was accepted
before the "file already exists" error.

## Local publish scripts

`scripts/publish_pypi.sh` still uploads with `PYPI_API_TOKEN` for a laptop
release. CI trusted publishing does not use that token. Prefer the GitHub
workflow once the publisher record exists.
