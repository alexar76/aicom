# Publish runbook — monorepo → Gitea (canon) + GitHub mirrors

How to get local changes into the canonical monorepo (Gitea) and out to the public
GitHub mirrors, without crossing the two up. **All pushes are run by a human** —
these scripts never auto-push from an agent.

## Mental model — three publish paths (mutually guarded)

| Script | Publishes | Target | Guard |
|--------|-----------|--------|-------|
| [`push_gitea_monorepo.sh`](../scripts/push_gitea_monorepo.sh) | **full** monorepo (history + satellites) | **Gitea#2** `alexar76/aicom` | refuses any `github.com` target |
| [`mirror_satellites.sh`](../scripts/mirror_satellites.sh) | one folder per satellite | **GitHub** | refuses any non-GitHub target |
| [`publish_aicom_factory.sh`](../scripts/publish_aicom_factory.sh) | trimmed factory `aicom` (**live** history, PRs accepted) | **GitHub** `<org>/aicom` | refuses anything that isn't `github.com/<org>/aicom` |

The guards make it impossible to accidentally push the full monorepo to GitHub
(leak) or publish a trimmed tree onto the Gitea canon.

**Gitea-only trees** (in the full monorepo push, stripped from the public factory):
`independent/` (e.g. Charon / KOVA / AEGIS ops) and `pantheon/` (art portal →
`pantheon.modelmarket.dev`). Both are listed in `aicom_publish_config.py` rsync
excludes and fail-closed in `publish_aicom_factory.sh`. Deploy Pantheon via
`./scripts/deploy_pantheon.sh`.

Attested Memory products live under **`attested/`** and are **Gitea-only**
(monorepo push via `./scripts/push_gitea_monorepo.sh`). They are excluded from
the GitHub factory mirror and blocked as a satellite (`github_published: false`)
until explicitly flipped. Layout: `attested/attested-memory-hub`,
`attested/attested-saas-gateway`.

Order for any release: **commit → push to Gitea → publish to GitHub.**

---

## 1. Commit (stage only your files)

Do **not** `git add -A` — leave unrelated untracked paths (e.g. `argus/.argus-warden-scan-memory/`)
alone. Review first:

```bash
git diff -- scripts/ docs/ README.md start.sh
```

Then commit the specific files (one or several logical commits — your call).

## 2. Push to Gitea#2 (canonical monorepo)

```bash
./scripts/push_gitea_monorepo.sh --dry-run   # preview: remote + pending commits
./scripts/push_gitea_monorepo.sh             # push to Gitea#2 alexar76/aicom only
```

Gitea#1 (`Superowner/aicom`) is not in this pipeline. The guard only *rejects* an
accidental GitHub target; the normal Gitea#2 path is transparent.

## 3. Publish `aicom` to GitHub (public factory, live history)

The factory script selects `--remote URL`, then `AICOM_FACTORY_REMOTE`, then a
configured GitHub push URL for `<org>/aicom` (for example the existing `gh` remote).
It leaves the canonical Gitea `origin` unchanged. Preview the selected target:

```bash
./scripts/publish_aicom_factory.sh --dry-run   # confirm: "Remote: …github.com…alexar76/aicom"
```

Run without `--dry-run` only once the output shows **github.com/alexar76/aicom**.
The script stops if no matching GitHub push URL exists or multiple GitHub factory
repositories are configured. In that case select one explicitly with
`AICOM_FACTORY_REMOTE` or `--remote`; an invalid explicit target is rejected.
Authentication still uses the configured SSH identity or `GH_PAT` / `GITHUB_TOKEN`.

Factory GitHub is **live** (same as `metis`): append-only, **no `--force`**, **PRs accepted**.
Before each factory publish, import any merged PRs:

```bash
./scripts/import_factory_pr.sh      # emits a reviewable patch
# review → git apply → commit → re-sync:
ALLOW_DIVERGENCE=1 ./scripts/publish_aicom_factory.sh
```

A divergence guard aborts the sync if an un-imported PR sits on the factory tip.

**Contributor credit:** external human contributors listed in
[`scripts/aicom-coauthors.txt`](../scripts/aicom-coauthors.txt) are appended as
`Co-authored-by:` trailers on the factory sync commit. Merged PR authors also stay
in git history now that the mirror is append-only. The publish output prints
`Crediting co-authors …`. The sanitizer (`scripts/sanitize_git_commit_meta.py`)
keeps those human trailers and strips AI/CI ones.

## 4. (Optional) Publish a satellite to GitHub

```bash
GH_PAT=<token> ./scripts/mirror_satellites.sh --satellite <id> --dry-run
GH_PAT=<token> ./scripts/mirror_satellites.sh --satellite <id>
```

Per-satellite mode comes from `history:` in [`scripts/satellite-map.yaml`](../scripts/satellite-map.yaml):

- **`mirror`** (default): squashed orphan snapshot, force-pushed (read-only; PRs overwritten).
- **`live`** (e.g. `metis`): append-only real history, normal push (no `--force`); **PRs accepted**.
  Before each live sync, import any merged PRs back into the monorepo first:
  ```bash
  ./scripts/import_satellite_pr.sh <id>      # emits a reviewable patch
  # review → git apply --directory=<path> → commit → re-sync:
  ALLOW_DIVERGENCE=1 ./scripts/mirror_satellites.sh --satellite <id>
  ```
  A divergence guard aborts the sync if an un-imported PR sits on the satellite tip.

Factory GitHub (`alexar76/aicom`) is **live** as well — see §3 and `./scripts/import_factory_pr.sh`.

---

## Current pending batch (2026-07-19)

Concrete commits for the changes currently in the working tree:

```bash
# A — satellites accept PRs (live history + reverse-import) + GitHub/Gitea target guards
git add scripts/satellite-map.yaml scripts/mirror_satellites.sh \
        scripts/import_satellite_pr.sh scripts/push_gitea_monorepo.sh \
        docs/repository-canonical-policy.md
git commit -m "feat(mirror): satellites accept PRs (live history + reverse-import) + GitHub/Gitea target guards"

# B — keep human Co-authored-by; credit aicom snapshot (Benjamin Ayivoh); guard GitHub target
git add scripts/sanitize_git_commit_meta.py scripts/aicom-coauthors.txt \
        scripts/publish_aicom_factory.sh
git commit -m "feat(mirror): keep human Co-authored-by; credit aicom snapshot (Benjamin Ayivoh); guard GitHub target"

# C — docs
git add docs/running.md docs/publish-runbook.md README.md start.sh
git commit -m "docs: running + publish runbooks; start.sh bootstrap-pw parse fix"
```

Then §2 (Gitea) → §3 (publish `aicom`, which credits Benjamin) → optionally §4 for `metis`.

## See also
- [trusted-publishing.md](trusted-publishing.md) — OIDC publish for crates.io, pub.dev, and PyPI.
- [running.md](running.md) — how to *run* the stack (core / full / dev container).
- [repository-canonical-policy.md](repository-canonical-policy.md) — monorepo-is-canon + live/mirror policy.
- [deploy-ecosystem.md](deploy-ecosystem.md) — full fleet redeploy reference.
