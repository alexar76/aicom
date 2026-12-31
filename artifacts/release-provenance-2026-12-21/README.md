# Releases with build provenance: WARDEN, ARGUS, HISTOR from GitHub Actions (prepared 2026-12-21)

VerifyMCP (2026-12-21) gave all three 48/100 for Provenance & Transparency: "no build-provenance attestation is
published". True: @aimarket/warden 0.43.5, @alexar76/argus3 0.6.3 and aimarket-histor 0.14.19 were uploaded by hand
(`npm publish`, `twine upload`), and npm and PyPI only attach a provenance attestation to an upload made from a CI
job with an OIDC identity (GitHub Actions or GitLab; not Gitea). Owner 2026-12-21: «ок, готовь».

## What is in main

| File | What |
|---|---|
| `histor/.github/workflows/publish-pypi.yml` | tag vX.Y.Z → tag equals `project.version` and has a CHANGELOG heading → scanner check, ruff, unit tests → `uv build` → release secret gate → PyPI Trusted Publishing with PEP 740 attestations (`pypa/gh-action-pypi-publish` v1.14.3, commit 7245906f) |
| `warden/.github/workflows/publish-npm.yml` | tag vX.Y.Z → tag equals `package.json` version → `npm ci` → `npm run prepublishOnly` (tests, red-team gate, ruleset, signed quality receipt, doc versions, one release a week) → `npm pack` → release secret gate → npm Trusted Publishing, `--provenance` |
| `argus/.github/workflows/publish-npm.yml` | replaces the NPM_TOKEN workflow: tag check → `npm ci`, `npm test`, build + `check-ws-bundle` (the prepack) → `npm pack` → release secret gate (bundled `package/node_modules/` left out) → Trusted Publishing, `--provenance` |
| `<package>/.github/release-gate/` | copies of `scripts/check_release_names.py` (new: the name rule of `publish_pypi.sh`, in Python), `verify_distribution_secrets.py` and `verify_structured_secrets.py`, so the mirror build runs the monorepo's secret gate |
| `scripts/check_release_mirror.py` | before a tag: builds offline the tree the sync would publish (`audit_satellite_exports.py`, the sync's own layout functions) and compares it file by file with a read-only clone of the mirror; also checks the gate copies and the version |

In every workflow only the `publish` job can request an OIDC token (`id-token: write`); it runs no code from the
repository or its dependencies (downloads the checked artifact, publishes it with `--ignore-scripts` or PyPI's own
action). All actions are pinned to full commit SHAs. Environments `npm` / `pypi` are named so a Trusted Publisher can
be bound to them and so a required reviewer can be added later.

## Checked here

- The gate passes the real archives: aimarket-histor 0.14.19 wheel and sdist, @aimarket/warden 0.43.5 tarball,
  @alexar76/argus3 0.7.0 tarball (`--skip-bundled`; without it viem's `utils/data/` paths and @noble/curves test-vector
  keys trip it). It refuses a planted `data/` file and a PRIVATE key named `*-public-key.pem`, passes a public PEM.
- HISTOR's build and gate steps run as written on a clean `git archive` of the package (Python 3.12, uv).
- `tar --exclude=… -xzf` order: GNU tar ignores `--exclude` after the archive name, so it comes first.
- The npm version test accepts 11.5.1+ and refuses 11.5.0, 11.4.9, 10.9.2.
- `check_release_mirror.py` on the live mirrors (2026-12-21 ~20:25 UTC, main `eab5324b3`): argus differs only by the
  gate copies not yet in main; warden by two unsynced files (`docs/landing/index.html`, `scripts/notary/viewer.mjs`);
  histor by the unsynced 0.14.20 work (MCP annotations, `/zh`). Exporter-written files (LICENSE, community files,
  badges) compare equal, so the comparison is against what the sync publishes, not the raw folder.
- Not run: the workflows themselves (they run on GitHub only) and `actionlint` (not installed).

## Order (colleague task §237)

GH_PAT, which the sync pushes with, cannot create or change files under `.github/workflows/`; GitHub refuses such a
push. So the three workflow files go up first through the web UI (Upload files, exact bytes from main), and only then
the normal sync, whose diff then holds no workflow change. Owner first binds the Trusted Publishers. Then
`check_release_mirror.py <pkg>` must say READY before any tag.

First release through it: ARGUS 0.7.0 (not yet on npm, §236 step 1 was a hand publish of a recorded tarball). The CI
tarball's sha256 is printed in the build log and can be compared with the recorded
`897eed80244c14645a77c0300ac6961527f1ac6080f8680a719e98f16ce53937`. Then HISTOR 0.14.20 (MCP tool annotations, VerifyMCP's
destructiveHint finding) and WARDEN's next version.
