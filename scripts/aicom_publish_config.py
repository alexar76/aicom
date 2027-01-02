#!/usr/bin/env python3
"""Load factory vs satellite paths from scripts/satellite-map.yaml."""

from __future__ import annotations

import fnmatch
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    yaml = None  # type: ignore

MAP_PATH = Path(__file__).resolve().parent / "satellite-map.yaml"

LOCAL_CONNECTION_PROFILES = ("*-mnemosyne-reality.json", "*-mnemosyne-vless.txt")

DEFAULT_RSYNC_EXCLUDES = [
    ".git",
    ".claude",
    ".cursor",
    ".kilo",  # Kilo Code local plugin/config — IDE tooling, not public source
    ".venv",
    ".venv-*",  # local test/tool environments are not satellite or factory source
    "venv",
    # Local quality-audit venv (Playwright browsers and site-packages). gitignored
    # via `.venv*/`, but an rsync exclude of `.venv` does not match `.venv-quality`.
    # The binaries tripped verify_mirror_secrets. Basename only — nothing tracked
    # lives under it.
    ".venv-quality",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".dart_tool",
    "build",
    # Swift PM / Xcode local build trees (warden/native/macos/.build, and the same
    # basename under desktop-integrations). gitignored; rsync still copies the
    # working tree, and `build` does not match a directory named `.build`. The
    # objects inside trip verify_mirror_secrets. Basename only — no tracked source
    # lives under `.build`.
    ".build",
    "dist",
    "target",  # Rust/Cargo build trees (e.g. awr/rust/target) — tens of thousands of files
    # Next.js local caches. gitignored, but rsync copies the working tree; turbopack
    # .sst blobs trip verify_mirror_secrets (raw-key-shape false positives).
    ".next",
    ".next-pulse-qa",
    ".ruff_cache",
    ".hypothesis",
    ".mesh_data",
    ".tmp-aicom-import",  # factory-import scratch — never mirror
    ".tmp*",  # agent/local TMPDIR under the monorepo root
    "data/prometheus",  # local Prometheus TSDB chunks — binary tombstones trip key-shape guard
    "data/signal-hunt",  # local hunt runtime (session_secret, signing key, sqlite) — gitignored; rsync still sees it
    # ── Secrets: NEVER rsync to the public mirror ──────────────────────────
    # rsync copies the working tree directly, so .gitignore does NOT protect
    # the mirror — these patterns are the only thing standing between local
    # secrets and a public push. Keep aligned with .gitignore's secret rules.
    ".env",
    ".env.*",
    ".mirror-forbidden-hosts*",  # local scan policy and backups contain private infrastructure addresses
    *LOCAL_CONNECTION_PROFILES,
    # Per-service env files cut from .env by scripts/security/service_env.py. They hold the
    # same secrets, and neither pattern above matches them (the basename is factory.env).
    "deploy/env",
    "session_secret",  # raw hub/game session seeds (e.g. data/signal-hunt/session_secret)
    "data/secrets",
    "data/private_product_git",  # trusted product Git history/index may contain private generated data
    "private_product_git",  # also protect custom data roots within the working tree
    "*.key",
    "*.pem",
    # `*.key` does NOT match `<service>_signing_key`, which is how every Ed25519 key in this
    # ecosystem is named. Added after finding the pre-publish guard blind to raw binary key files.
    "*_signing_key",
    # …and `*_signing_key` did not match `data/.treasury_scanner_ref_key`, which reached the
    # publish tree and was stopped only by verify_mirror_secrets. This list had drifted from the
    # one in mirror_satellites.sh — two parallel secret lists, and this copy was missing
    # dataset_salt, *.pem, *_vrf_sk and .env.* as well. `*_key` is the general form; keep it,
    # and keep the narrower patterns above it so the intent of each stays readable.
    # Nothing tracked by git matches these, so the mirror loses no real content.
    "*_key",
    # The post-quantum half of every signing key is written next to it as `<key>_mldsa`
    # (hex text, ~12 KB) — `*_key` stops at the suffix and the key-shape guard only looks at
    # small binary files, so nothing caught it.
    "*_mldsa",
    "*_signing_key*",
    # Registry publish tokens and runtime databases a satellite's own .gitignore holds back
    # today; the mirror must not depend on every satellite remembering to.
    ".npmrc",
    ".npmrc.*",
    "*.db",
    "*.db-wal",
    "*.db-shm",
    "*.sqlite",
    "*.p12",
    "*.pfx",
    "*.jks",
    "*.keystore",
    "id_rsa*",
    "id_ecdsa*",
    "id_ed25519*",
    "*.age",
    "*.tfstate",
    "*.tfstate.*",
    "*_vrf_sk",
    "dataset_salt",
    "*_ed25519",
    "conductor_key",
    "data/remediation",
    "*.enc",
    "EXTRACTION_REPORT.md",
    "data/state",
    "data/channels.db",
    "data/channels.db-shm",
    "data/channels.db-wal",
    # Local operator dumps. gitignore does not stop rsync; they are not source.
    "data/uni_settlements.jsonl",
    "data/water_quality_history.json",
    # Workshop launchers keep keys and generated secrets in .runtime/.
    ".runtime",
    ":memory:",
    ":memory:-wal",
    ":memory:-shm",
    "*.sqlite3",
    "*.sqlite3-wal",
    "*.sqlite3-shm",
    "data/funnel",
    "data/signups.json",
    "web/frontend/test-results",
    "web/frontend/tsconfig.tsbuildinfo",
    "contracts/zk/.tools",
    "contracts/evm/broadcast",
    "*.egg-info",
    # Held only by the shell mirror before the two lists were reconciled. The comment in
    # scripts/mirror_satellites.sh has always said "keep aligned with
    # scripts/aicom_publish_config.py"; they had drifted by 21 patterns, including
    # `*_key`, `conductor_key`, `*_ed25519` and `session_secret` — i.e. the shell path
    # would have shipped key material the Python path excluded. The shell now READS this
    # list instead of keeping a copy, so the drift cannot come back.
    ".DS_Store",
    "broadcast",
    # On Gitea (full monorepo), not on public GitHub. Satellite mirrors rsync
    # from this list (list-rsync-excludes), not from FACTORY_LOCAL_EXCLUDES.
    "independent",
    # Pantheon art portal (pantheon.modelmarket.dev) — Gitea only; not a GH satellite.
    "pantheon",
    # The blog at modelmarket.dev/blog (posts, build and deploy scripts) — Gitea only.
    "modelmarket-blog",
    # Cite-desks family stays out of every *other* satellite and the factory.
    # Do not list "emberline" here: that name is the fire sub-desk inside
    # cite-desks/, and the parent satellite must ship it. Factory trim still
    # excludes the whole tree via FACTORY_LOCAL_EXCLUDES.
    "cite-desks",
    "pingblip",
    "community-landing",
    # Domain operator kit is satellite alexar76/domain-operator-kit (map id domain-kit).
    # Named here so classify_root stays "excluded" and the tree never enters the
    # trimmed factory. The satellite mirror rsyncs the directory contents; this
    # pattern matches a path component named domain-kit, not those contents.
    "domain-kit",
    # Blind receipt verifier. Same rule as pingblip: monorepo only.
    "protocol-v2-receipt-from-spec",
    "protocol-v2-from-spec-rs",
    "protocol-v2-federator-go",
    # Raw key seed kept next to logos/ for operator use. gitignore is not
    # enough: satellite rsync copies the working tree, not `git ls-files`.
    "unused",
]

# Never rsync to public factory remote (alexar76/aicom). Monorepo .gitignore covers
# local git only — publish_aicom_factory.sh uses rsync, not git add.
# Keep aligned with .dockerignore (IDE/CI) and mirror_satellites.sh hygiene.
# Campaign work remains tracked in the private monorepo. The public snapshot
# uses a separate index populated by the factory exporter.
FACTORY_PROMO_EXCLUDES = [
    "artifacts/external-signals-*",
    "artifacts/youtube-reshoot-audit-*",
    "artifacts/external-social-*",
    "artifacts/social-regions-followup-*",
    "artifacts/external-mentions-*",
    "artifacts/external-backlinks-*",
    "artifacts/external-links-*",
    "artifacts/growth-opportunities-*",
    "artifacts/ecosystem-global-*/russian-social",
    "artifacts/ecosystem-follow-*/backlinks",
    "artifacts/*/publication/public-assets-verification.json",
    "docs/evidence/hub-operator-recruiting-*",
    "artifacts/glama-draft-check-*",
    "artifacts/glama-figures-*",
    "artifacts/glama-illustrations-*",
    "artifacts/glama-simple-charts-*",
    "artifacts/article-quality-*",
    "artifacts/devto-*-20*",
    "artifacts/histor-revision-devto-*",
    "artifacts/histor-subregistry-article-*",
    "artifacts/warm-circle-lines-*",
    "artifacts/*/publication/devto-*.json",
    "artifacts/*/promo-publication.json",
    "artifacts/git-all-review-*/blog-static*",
    "docs/growth",
    "docs/awesome-list-submissions.md",
    "docs/awesome-submissions",
    "docs/launch-kit.md",
    "docs/evidence/devto-*",
    "docs/evidence/pingblip-hook-test-*",
    "docs/evidence/external-social-*",
    "docs/evidence/external-mentions-*",
    "docs/evidence/external-growth-*",
    "docs/evidence/external-deep*-20*",
    "docs/evidence/external-expanded-*",
    "docs/evidence/ecosystem-growth-audit-*",
    "docs/evidence/histor-growth-*",
    "docs/evidence/histor-warden-console-hn-*",
    "docs/evidence/reply-queue-*",
    "docs/evidence/unanswered-comments-*",
    "docs/evidence/promo-materials-move-*",
    "awr/adoption/outreach",
    "data/blog",
]

FACTORY_LOCAL_EXCLUDES = [
    *FACTORY_PROMO_EXCLUDES,
    # Local Dependabot / code-scanning / secret-scanning dumps (never ship).
    "dep_errors",
    "dep_errors_*",
    "artifacts/github-promo-audit-*",
    # Untracked leftovers in the owner's working tree that rsync shipped to alexar76/aicom:
    # 2026-09 PyPI build outputs (hub 3.7.0 wheels beside a 3.15 hub), an old fix scratch
    # directory and two one-off UI probes. Exact names also document known leftovers.
    "dist-pypi-*",
    "dist-pypi-20260926",
    "dist-pypi-20260926-v370",
    "relay-scout-fix",
    "test_ui_check.mjs",
    "test_ui_deep.mjs",
    "AGENTS.md",  # this workspace's rules for coding agents — not factory content
    ".cursor",
    ".claude",
    ".kilo",  # Kilo Code tooling root — classify as excluded (same class as .cursor)
    ".gitea",
    ".github",  # monorepo-only mirror workflows; factory gets ci/pages/security-scan + ISSUE_TEMPLATE via publish_aicom_factory.sh
    "ecosystem-README.md",  # ecosystem-root overview — the public factory repo (alexar76/aicom) keeps its own README.md
    "scripts/gitea-targets.yaml",  # internal Gitea hosts/IPs — must never reach the public mirror
    "scripts/scrub_private_hosts.sh",  # contains private-host needles by design; never ship to public factory
    "docs/gitea-publishing.md",  # internal ops memo (references internal Gitea hosts)
    # Recovery notes record the private sandbox host on every row. They stay on
    # Gitea; the public factory must not receive that host.
    "docs/evidence/mcp-sdk-recovery-2026-10-24",
    # Historical PayPal MCP tools/list replay lockfile — evidence only; Dependabot
    # treated it as product. Keep on Gitea; factory mirror must not ship the lock.
    "docs/evidence/paypal-mcp-drift-2026-11-11",
    # Kit overlays copied into artifacts/ for one-off HISTOR/A2A experiments — not
    # product runtime. CodeQL rescans of these trees reopened factory CS alerts.
    "artifacts/histor-mldsa44-own-*",
    "artifacts/histor-xcheck-older-reads-*",
    "artifacts/histor-seo-*",
    "artifacts/hub-a2a-card-signing-*",
    # Archived npm-security snapshot: Dependabot treated the nested axios lockfile
    # as a live frontend (alerts #54/#55, PR #14). Keep the pack on Gitea.
    "artifacts/npm-security-2026-10-28",
    # Laptop study dumps. README: nothing here is published. Raw tool-call logs
    # include a Stripe test secret captured from a sandbox vault_store_credential
    # call; GitHub push protection blocked factory publish 2026-12-31. Gitea keeps
    # the packs. Public summaries already live on histor.modelmarket.dev/datasets.
    # Lists what HISTOR's sandbox does not see yet; stays on Gitea until the gaps are closed.
    "research/sandbox-traps",
    "artifacts/version-lab-studies-2026-12-30",
    "artifacts/version-lab-laptop-2026-12-28",
    "artifacts/version-lab-2026-12-27",
    "artifacts/version-lab-2026-12-26",
    # Hub ARD10 and HISTOR v2 takeover snapshots. CodeQL #524–#529 sat on these
    # copies, not on live product trees. Keep the packs on Gitea.
    "artifacts/hub-3240-ard10-2026-12-21",
    "artifacts/histor-v2-takeover-2026-12-20",
    # Remove a previously copied policy file from existing factory clones too.
    "scripts/.mirror-forbidden-hosts*",
    # Fleet diagnostics and security rollout inventories are operator evidence,
    # not public factory documentation. Keep them in the Gitea monorepo.
    "artifacts/security-rollout-*",
    # Dated security audit / follow-up dumps embed private fleet hostnames and
    # IPs (ssh-*, runtime-status, reboot/connectivity logs). Blocked factory
    # publish 2026-12-05. Pattern covers all dated packs; Gitea keeps the trees.
    "artifacts/security-audit-*",
    # The same for the audit reports kept in docs/ (host addresses, paths of key files).
    "docs/security-audit-*",
    "artifacts/security-followup-*",
    # x402 paid-volume measurement packs include .xz logs that trip the raw-key
    # seed-shape heuristic (compressed binary ≠ a signing key). Gitea only.
    "artifacts/x402-paid-volume-*",
    # Records about a seller who reviews what is published about them
    # (scripts/seller_review_registry.json): nothing that names their services next to a number is
    # published before they have seen it. These folders are private working records. Gitea only. A new record about a
    # registered seller that is neither here nor in SELLER_NAMED_PUBLIC stops the publish
    # (check-seller-records); the folders below are
    # also removed from the factory clone by purge_factory_local_paths.
    "artifacts/hub-delivery-record-yutao-*",
    "artifacts/hub-yutao-route-reconciliation-*",
    "artifacts/hub-probe-ms-2026-11-25",
    "artifacts/hub-observed-priorseal-2026-11-11",
    "artifacts/hub-outside-records-2026-11-14",
    # Private correspondence filenames, even if a pack is copied out of artifacts/.
    # artifacts/* already keeps snapshot packs off the factory; these catch a
    # private-review.txt, mailbox dump or .eml/.mbox that lands under docs/ or
    # another public root. check-private-correspondence then refuses the tree.
    "**/private-review*",
    "**/private_review*",
    "**/private review*",
    "**/*correspondence*",
    "**/*mailbox-dump*",
    "**/*mailbox_dump*",
    "**/*mailbox dump*",
    "**/*mail-dump*",
    "**/*mail_dump*",
    "**/*.mbox",
    "**/*.eml",
    "docs/evidence/fleet-*",
    # Native social-page captures can contain embedded infrastructure literals;
    # the public summaries and source links remain available separately.
    "docs/evidence/external-use-pass4-2026-10-30/social/lobsters-native-stories.html",
    "docs/evidence/**/social/raw",
    # External scrape dumps (API tokens / session literals in raw bodies).
    # Summaries stay in the factory; Gitea keeps the full monorepo copies.
    "artifacts/external-links-deeper-2026-11-10/code/bodies",
    # Regional social scrape: root search JSON embeds S3 pre-signed X-Amz-Credential
    # (temporary ASIA… key IDs). GitHub secret scanning #1 on alexar76/aicom 2026-11-12.
    "artifacts/external-social-regional-deeper-2026-11-09/root",
    # Operator migration / fleet audits embed private host literals. Gitea keeps
    # the full trees; the trimmed factory must not.
    "artifacts/admin-vps-backup-move-*",
    "artifacts/admin-vps-migration-audit-*",
    # HISTOR relaxations rollout kits name private hosts / rebind paths; blocked
    # factory publish 2026-11-24. Pattern covers dated packs; Gitea keeps them.
    "artifacts/histor-relaxations-*",
    # Dated ecosystem audit / P1 remediation kits (host literals, SSH inventory).
    # Wildcard covers 2026-11-10 onward; growth packs (ecosystem-next/chains/…) stay.
    "artifacts/ecosystem-audit-*",
    "artifacts/ecosystem-p1-*",
    "artifacts/histor-migration-2026-11-10",
    "artifacts/hub-functional-recheck-2026-11-08",
    "artifacts/hub-public-endpoints-audit-2026-11-08",
    "artifacts/mfa-stage3-restore-2026-11-09",
    "artifacts/multica-qa-runner-2026-11-10",
    "artifacts/multica-security-2026-11-10",
    "artifacts/sandbox-images-2026-11-08",
    # GitHub pre-receive rejects >100 MB blobs; these evidence packs stay on Gitea only.
    # 2026-11-12 factory push: npm.zip 210 MB; changes.jsonl.gz 73 MB (warn).
    "artifacts/warden-histor-security-2026-11-10",
    "artifacts/histor-hf-viewer-fix-2026-11-09",
    # Operator HISTOR AI Catalog rollout kit embeds the private host; Gitea only.
    "artifacts/histor-ai-catalog-rollout-2026-11-12",
    # Operator HISTOR RFC 8785 rollout kit; Gitea only (host literals / ops paths).
    "artifacts/histor-rfc8785-rollout-2026-11-14",
    # HISTOR backup move kit names private hosts; blocked factory publish 2026-11-15.
    "artifacts/histor-backup-move-2026-11-14",
    # HISTOR host move of 2026-12-08: README, kit and evidence name private hosts;
    # blocked factory publish 2026-12-09. Gitea keeps the tree.
    "artifacts/histor-host-move-*",
    # Operator rollout notes name private fleet IPs (factory gate 2026-12-29).
    # Same class as histor-ai-catalog-rollout / nginx-container-rollout: Gitea
    # keeps the packs; the public factory must not receive the host literals.
    "artifacts/histor-web-reader-rollout-2026-12-28",
    "artifacts/independent-start-link-2026-12-22",
    "artifacts/lottery-demo-2026-12-27",
    # Untracked local files at the repo root (a VLESS config and a reality dump
    # with private endpoints). They are not part of any commit; keep them out of
    # a working-tree rsync. Blocked factory publish 2026-12-09.
    "138-mnemosyne-*",
    # Untracked local payment-capture dump at the repo root. Not source; rsync
    # would otherwise ship it and check-roots would refuse the unclassified name.
    # Blocked factory publish 2026-12-29. Working tree keeps the folder.
    "capture-20261229T165918Z",
    # HISTOR sandbox observer rollout/fix notes name private hosts; blocked factory
    # publish 2026-11-17. Pattern covers dated packs; Gitea keeps the trees.
    "artifacts/histor-observer-*",
    # Social-growth measurement packs embed private edge SSH defaults (e.g.
    # measure_distribution.py --edge root@…). Blocked factory publish 2026-11-20.
    # Pattern covers dated packs; Gitea keeps the trees.
    "artifacts/social-growth-*",
    # HISTOR cosigned rollout kits embed private host literals and ops rebind
    # scripts (rebind-after.sh). Blocked factory publish 2026-11-21. Pattern
    # covers dated packs; Gitea keeps the trees.
    "artifacts/histor-cosigned-*",
    # Local hub release kit with a checked-in release-venv (broken symlinks trip
    # verify_mirror_secrets wc redirects and stall the factory publish). Gitea only.
    "artifacts/hub-3.17.0-2026-10-31",
    # Hub 3.22.0 rollout kit embeds private host literals (factory gate 2026-11-21).
    "artifacts/hub-3.22.0-rollout-2026-11-21",
    "artifacts/nginx-container-rollout-2026-11-20",
    # PingBlip stays off GitHub; series/redeploy packs hold absolute local ffconcat
    # paths and large media that tripped verify_mirror_secrets (FileNotFoundError on
    # PB71.ffconcat) during the atlas Pages fix publish. Gitea only.
    "artifacts/pingblip-*",
    # Hub version rollout kits embed private hostnames (competing-lab, skopos-vps)
    # and ops paths. Blocked factory publish 2026-11-21 on hub-3.22.0. Gitea only.
    "artifacts/hub-*-rollout-*",
    # Local npm pack receipts (tgz + multi-MB pack.json). Not needed on the public
    # factory; scanning them bloated verify_mirror_secrets and overlapping publishes
    # deleted the temp clone mid-walk (FileNotFoundError on pack.json, exit 143).
    "artifacts/npm-release-*",
    # Addon-declaration signing workdir: raw 64-byte Ed25519 *signatures* (not key
    # seeds). verify_mirror_secrets' raw-key-shape heuristic flags them. Keep the
    # statements/inputs on Gitea; do not weaken the global 64-byte guard.
    # work/ is the default kit path; work-*/ covers named sessions (e.g. work-sym106).
    "artifacts/addon-declarations-*/work/*.sig",
    "artifacts/addon-declarations-*/work-*/*.sig",
    # Router-wording/name/category declaration kits use decl-work/ for the same raw
    # 64-byte Ed25519 signatures (factory gate 2026-12-13). Statements and inputs
    # publish; the binary .sig files stay on Gitea.
    "artifacts/router-*/decl-work/*.sig",
    # Durable form: any artifacts kit (param-examples-*, boundary-clause-*, future
    # declaration sessions) using decl-work/ for raw Ed25519 signatures. Gate hit
    # 2026-12-16 on param-examples-2026-12-14 + boundary-clause-2026-12-14. Gitea keeps
    # the .sig files; the scanner stays strict.
    "artifacts/*/decl-work/*.sig",
    # Dynamis 0.2.1 release checksum signature: 384-byte binary blob that trips the
    # raw-key-shape guard (factory gate 2026-12-13). SHA256SUMS and README publish.
    "artifacts/dynamis-agent-0.2.1-release-2026-12-12/SHA256SUMS.sig",
    # Dynamis stage-3 rollout notes and PQ-TLS nginx fleet scripts name private hosts
    # (factory gate 2026-12-13). Gitea keeps the trees.
    "artifacts/dynamis-stage3-2026-12-13",
    "artifacts/fleet-pq-tls-2026-12-12",
    # HISTOR xcheck protocol kit embeds private host/IP (factory gate 2026-12-04).
    # Gitea keeps the tree; trimmed factory must not.
    "artifacts/histor-xcheck-protocol-*",
    # Warden reach measurement pack embeds private host/IP in measure.sh
    # (factory gate 2026-12-04). Gitea keeps the tree.
    "artifacts/warden-reach-*",
    # Server-cards-vs-served measurement pack embeds private host/IP in the
    # reproduce SSH line (factory gate 2026-11-28). Gitea keeps the tree.
    "artifacts/server-cards-vs-served-*",
    "**/release-venv",
    "**/release-venv/**",
    "docs/evidence/histor-migration-check-2026-11-11",
    # Launchgate / billing / HISTOR release evidence packs are tens of thousands of
    # tiny req/resp files; verify_mirror_secrets walks every file with wc and stalls
    # factory publish for hours (SIGTERM'd mid-scan 2026-11-21). Gitea keeps them.
    "docs/evidence/launchgate-*",
    "docs/evidence/kevin-fake-billing-*",
    "docs/evidence/kevin-annotations-*",
    "docs/evidence/histor-warden-release-*",
    "docs/evidence/histor-full-observations-*",
    "docs/evidence/external-signals-*",
    "docs/evidence/external-use-*",
    "docs/evidence/acs38-*",
    "docs/evidence/arhan-*",
    "docs/evidence/textokit-*",
    "docs/evidence/warden-thresholds-*",
    "docs/evidence/jakub-review-*",
    "docs/evidence/first-agent-call-*",
    # pytest tracebacks print the API keys the tests mint in temporary hub databases (aimk_…, 14 of them).
    # They are not real keys, but the token gate rightly refuses literals; Gitea keeps the logs.
    "docs/evidence/tensorfeed-receipts-2026-10-30/deploy/full-suite-live-v1-*.log",
    # Raw page and search bodies scraped on 2026-11-10 carry private host literals; the summaries publish.
    "artifacts/external-components-2026-11-10/core/bodies",
    "artifacts/external-components-2026-11-10/products/raw",
    "artifacts/external-matrix-gaps-2026-11-10/root/obsidian-readme-retry.raw",
    # External / independent scrape primary bodies embed private host literals
    # (factory gate 2026-11-17). Indexes and findings.json stay; Gitea keeps bodies.
    "artifacts/external-code-audit-*/primary",
    "artifacts/independent-links-*/primary",
    # Operator scripts and notes that name the HISTOR host (moved 2026-11-11) and the LLM
    # routing hosts. They run from the monorepo; the public factory does not need them.
    "scripts/deploy_histor.sh",
    "scripts/llm_fleet.yaml",
    "scripts/switch_llm_profile.sh",
    "docs/llm-routing-profiles.md",
    "data/channels.db",  # local SQLite runtime — never mirror to public factory
    "data/uni_settlements.jsonl",  # local settlement dump — not source
    "data/water_quality_history.json",  # local sensor history dump — not source
    ".runtime",  # workshop keys and generated secrets (rsync ignores .gitignore)
    "data/signal-hunt",  # local hunt runtime secrets/DB — never mirror to public factory
    "contracts/zk/.tools",
    "contracts/evm/broadcast",  # Foundry broadcast artifacts (gitignored locally; rsync still sees them)
    "data/funnel",
    "data/signups.json",
    "web/frontend/test-results",
    "web/frontend/tsconfig.tsbuildinfo",
    ".next",
    ".next-pulse-qa",
    # ── Secret belt-and-braces (also in DEFAULT_RSYNC_EXCLUDES) ─────────────
    # Duplicated here so a future refactor that drops one list still blocks
    # secrets from reaching the public mirror.
    ".env",
    "deploy/env",
    "session_secret",
    "data/secrets",
    "*.key",
    "*.enc",
    "contracts/solana/keys",  # Solana program/deploy keypairs — never reach the public mirror
    # Ed25519 signing keys are named `<service>_signing_key`, NOT `*.key`, so the pattern above never
    # matched a single one of them. They survived only because the mirror commits from the git index
    # and .gitignore happened to cover them — and `data/remediation/` was one path it did not cover,
    # leaving the conductor's key (it signs the DeployOrders a node agent executes) exposed to any
    # publish run. Explicit patterns, because "it is gitignored" is one layer, not three.
    "*_signing_key",
    "*_ed25519",
    "conductor_key",
    "data/remediation",  # conductor signing key + A2A observer DB + deploy-order journal
    "EXTRACTION_REPORT.md",
    # Internal planning (an old security audit with file:line findings, the monetization
    # plan): monorepo only.
    "plans",
    # The backup topology: which host receives every backup, its repo paths, passphrase
    # locations, key names and its address-restricted port. The scripts stay public.
    "deploy/backup/README.md",
    # eSIM vhost allow-list for the private test stand. The address stays in this
    # monorepo so the host deploy keeps working; it must not reach the public mirror.
    "deploy/nginx/esim.modelmarket.dev.conf",
    # eSIM vhost allow-list for the private test stand. The address has to stay
    # in this file for the host deploy; the public mirror must not receive it.
    "deploy/nginx/esim.modelmarket.dev.conf",
    # Build artifacts — regenerate via school/build.py / deploy_edu_school.sh
    "edu-landing",
    # Tracked on Gitea; stripped from the public GitHub factory/satellite rsync.
    "independent",
    "pantheon",
    "modelmarket-blog",
    "emberline",
    "cite-desks",
    # Attested Memory family + SaaS deploy contour — Gitea only until
    # github_published is flipped. Never ship host/deploy runbooks, compose
    # wiring, or product-shell trees on the public factory mirror.
    "attested",
    # Private forecast/paper-trading Docker service on the attested host (deploy.sh,
    # compose, host paths, ssh access notes) — Gitea only; not a GitHub satellite.
    "forecast-watch",
    "pingblip",
    "community-landing",
    "domain-kit",  # satellite alexar76/domain-operator-kit; excluded from the trimmed factory
    # Local creative/output packs (e.g. Instagram renders) — Gitea only; not factory.
    "output",
    "protocol-v2-receipt-from-spec",
    "protocol-v2-from-spec-rs",
    "protocol-v2-federator-go",
    "SAAS_PROJECTS.md",
    "saas-compose.yml",
    "saas-edge",
    "saas-landing",
    "scripts/deploy_attested_memory.sh",
    "personal-attested-memory",
    "team-memory-os",
    "expert-memory-market",
    # Local scratch from import_factory_pr / agent TMPDIR — rsync ignores .gitignore.
    ".tmp-aicom-import",
    ".tmp*",
    # .gitignore already refuses these; rsync copies the working tree and does not
    # read it. The Stripe sandbox holds a test hub key (hub-key, not *.key). The
    # Histor Zenodo dumps and the paid-survey buyer log are local captures.
    # Snapshot packs under artifacts/ are operator evidence, not live product.
    # After factory tip f81badd they were scanned as if they were source: CodeQL
    # 21 and extra Dependabot lockfiles. Keep only the public Kaggle notebook.
    # Gitea keeps the full trees. See FACTORY_ARTIFACT_KEEP.
    "artifacts/*",
    # Narrow: artifacts/kaggle-histor stays. See .gitignore and 9d4e0ef.
    "artifacts/stripe-reversals-sandbox",
    "artifacts/stripe-tax-sandbox",
    "artifacts/histor-zenodo-*",
    # Dated local scan dump (OSV copies and logs). Not source; rsync would
    # otherwise publish it because it is not gitignored.
    "artifacts/security-audit-2026-10-25",
    # Same day's local codec and migration scan dumps. Not source; rsync would
    # otherwise publish them because they are not gitignored.
    "artifacts/security-bincode-2026-10-25",
    "artifacts/security-migration-2026-10-25",
    # Local source-security evidence can describe unfixed deployments and must
    # never leave this workspace through the factory rsync export.
    "artifacts/code-security-*",
    # Local quality-audit dumps are internal evidence. The 23rd includes raw
    # pytest XML with token-shaped test values; the 24th held a live key.
    "artifacts/quality-audit-2026-10-23",
    "artifacts/quality-audit-2026-10-24",
    # Local rollout/install evidence includes copied virtualenvs, dependency
    # caches, and private-host diagnostics. Keep the product sources public.
    "artifacts/oracle-metis-rollout-2026-10-28",
    "artifacts/system-verification-2026-10-28",
    "artifacts/external-deep-2026-10-29",
    # Fleet operations records (container OS rollouts, security maintenance, disk
    # cleanup, per-host overlays) name our private hosts; the mirror's host check
    # refused them on 2026-11-03. They stay on Gitea.
    "artifacts/container-high-critical-2026-10-31",
    "artifacts/container-os-security-2026-10-31",
    "artifacts/security-maintenance-2026-10-31",
    "artifacts/disk-cleanup-2026-11-02",
    "artifacts/emberline-web-index-2026-11-01",
    "artifacts/skopos-own-traffic-2026-11-01",
    # 2026-11-06/07 fleet ops / hub / lottery evidence: private IPs and a raw
    # key-shaped seed in a dind log. Stay on Gitea; factory secret scan refuses them.
    "artifacts/security-audit-2026-11-06",
    # Ops-only vulnetix / OSSGadget dumps. Concurrent factory rsyncs raced on
    # nested dirs and a large JSON under these trees (rm ENOTDIR / utimensat EOF).
    "artifacts/security-audit-2026-11-07",
    "artifacts/security-review-2026-10-30",
    "artifacts/backup-admin-repair-2026-11-07",
    "artifacts/backup-dedup-2026-11-07",
    "artifacts/fleet-resource-check-2026-11-07",
    "artifacts/fleet-resource-check-2026-11-07-after-lottery",
    "artifacts/hub-interop-remediation-2026-11-07",
    "artifacts/hub-knocking-diagnostics-2026-11-07",
    "artifacts/hub-knocking-log-audit-2026-11-07",
    "artifacts/hub-security-recheck-2026-11-07",
    "artifacts/lottery-migration-2026-11-07",
    # Untracked local conformance probe; rsync would otherwise ship host literals.
    "tests/test_protocol_conformance_transport.py",
    # A public ECDSA test vector (rfc6979 secp521r1) whose test private key trips
    # gitleaks' generic-api-key rule and stops the pre-publish scan. The vendored
    # patch and its other files publish; this fixture stays on Gitea.
    "security/vendor/elliptic/p521-leading-zero.fixture.json",
    # Version-lab study corpus: generated request text contains example tokens,
    # chain addresses and a synthetic PII blob that gitleaks generic-api-key
    # flags. Not a live credential. Keep the jsonl on Gitea; factory ships the
    # rest of the lab kit.
    "scripts/ops/version-lab/edits.jsonl",
    # Preserve the clean package index used by the startup-regression reproducer.
    "docs/evidence/histor-full-observations-2026-10-27/hub/baseline-wire.json",
    "docs/evidence/histor-full-observations-2026-10-27/hub/recheck-wire.json",
    "docs/evidence/histor-release-0.4.2-2026-10-27/release.json",
    "docs/evidence/histor-release-0.4.2-2026-10-27/sandboxes.json",
    # Page snapshots left uncommitted. They are not factory docs.
    "docs/evidence/external-presence-2026-10-24",
    "scripts/delivery-survey/buy.jsonl",
    "iphone-awg.conf",
    # Host-local WireGuard/pfctl killswitch scripts (root). Same class as
    # iphone-awg.conf: laptop VPN ops with private endpoints. .gitignore alone
    # is not enough — factory publish rsyncs the working tree.
    "killswitch-*.sh",
    "killswitch-on.sh",
    "killswitch-off.sh",
    *LOCAL_CONNECTION_PROFILES,
    "data/logos",
]


# Everything at the monorepo ROOT that the public factory mirror is allowed to carry.
# The exclusion lists above are a DENY-list, and a deny-list has one failure mode: a
# private directory created tomorrow is public by default until somebody remembers to
# add it — plans/, promo/ and .momus/ reached alexar76/aicom exactly that way.
# `check_roots()` closes the gap: every TRACKED root entry must be either excluded above,
# a satellite root from satellite-map.yaml, or named here. A new root that is none of the
# three fails the publish preflight and the test suite, and whoever adds it decides which
# list it belongs to. Snapshot of what was public on 2026-09-11 — behaviour-preserving;
# the REVIEW markers are the owner's call, not this change's.
PUBLIC_FACTORY_ROOTS = frozenset([
    '.claude-plugin',  # Claude marketplace catalog for hosted Hub MCP + WARDEN skills
    '.coveragerc',
    '.devcontainer',
    '.dockerignore',
    '.gitignore',
    '.momus',  # public by design: the signed fix-provenance chain momus/docs/fix-provenance.md cites
    'CHANGELOG.md',
    'CODE_OF_CONDUCT.md',
    'CONTRIBUTING.md',
    'CONTRIBUTORS.md',
    'Dockerfile',
    'Dockerfile.remediation-fix',
    'LICENSE',
    'README.md',
    'ROADMAP.md',
    'SECURITY.md',
    'agent-skills',  # Cursor/Claude skills: Hub MCP paste-URL + WARDEN firewall
    'agents',
    'apps',
    'artifacts',  # public kaggle-histor notebook stays; snapshot packs are excluded via artifacts/*
    'awr',
    'batch-demo.sh',
    'cli',
    'config',
    'config.yaml',
    'contracts',
    'core',
    'data',
    'demo.sh',
    'deploy',
    'director',
    'docker-compose.build-worker.yml',
    'docker-compose.core.yml',
    'docker-compose.dind-rootless.yml',
    'docker-compose.dind.yml',
    'docker-compose.everything.yml',
    'docker-compose.host-docker.yml',
    'docker-compose.host-gateway.yml',
    'docker-compose.pg.yml',
    'docker-compose.prod.yml',
    'docker-compose.remediation-fix.yml',
    'docker-compose.secrets.yml',
    'docker-compose.split.yml',
    'docker-compose.yml',
    'docs',
    'ecosystem-landing',
    'entrypoint.sh',
    'examples',  # n8n order-check workshop; runtime secrets stay in .runtime/
    'finance_schemas.py',
    'finance_stats.py',
    'grafana',
    'hestia-agents',
    'llm',
    'main.py',
    'marketplace_taxonomy.py',
    'multica',  # Multica setup manuals + community skill + agents pack (DEV.to / Show and tell)
    'npm-reserve',
    'okx-a2mcp',  # OKX.AI A2MCP edge for HISTOR + WARDEN (deploy/nginx apex /a2mcp)
    'orchestrator',
    'package-lock.json',
    'package.json',
    'packaging',
    'pipeline_worker.py',
    'pov-demo',  # Pay-on-verified live demo sellers + buyer (docs/pay-on-verified-*)
    'praxis',
    'product_pnl.py',
    'prometheus.yml',
    'promo',  # public launch-post templates and the UTM generator, linked from docs/launch-kit.md
    'pull_request_template.md',
    'pyproject.toml',
    'pytest.ini',
    'reference_templates',
    'research',  # malware-feed study the public docs link; no private host in the tree
    'requirements-local-image.txt',
    'requirements.txt',
    'run-compose.sh',
    'run.sh',
    'scripts',
    'security',
    'services',  # operator diagnosis provider (aicom.diagnosis/1); factory source, not a satellite
    'seo-landings',
    'start.sh',
    'tests',
    'transcription-landing',  # public modelmarket.dev /services/transcription free-quote page
    'uni',
    'uv.lock',
    'web',
])


def classify_root(name: str, *, satellite_paths: set[str] | None = None) -> str:
    """'excluded' | 'satellite' | 'public' | 'unclassified' for one root entry."""
    patterns = [*DEFAULT_RSYNC_EXCLUDES, *FACTORY_LOCAL_EXCLUDES]
    if any(fnmatch.fnmatch(name, pat) or name == pat.rstrip("/") for pat in patterns):
        return "excluded"
    if satellite_paths is None:
        satellite_paths = set(factory_exclude_paths())
    if name in satellite_paths:
        return "satellite"
    if name in PUBLIC_FACTORY_ROOTS:
        return "public"
    return "unclassified"


def _shipped_roots(base: Path) -> list[str]:
    """Top-level entries the factory export would carry: tracked ones, and untracked ones
    .gitignore does not cover. The export rsyncs the working tree and the publish clone
    runs `git add -A`, so an untracked, unignored root ships exactly like a tracked one;
    only ignored files stay behind."""
    out = subprocess.run(["git", "-C", str(base), "ls-files", "-z", "--cached", "--others",
                          "--exclude-standard"],
                         capture_output=True, text=True, check=True).stdout
    return sorted({p.split("/", 1)[0] for p in out.split("\0") if p})


def check_roots(base: Path | None = None) -> list[str]:
    """Root entries that would reach the public mirror without anyone deciding so."""
    root = base or MAP_PATH.parent.parent
    # One configuration snapshot per audit: parsing YAML for each root made this
    # read-only check exceed the CI test deadline under coverage.
    satellite_paths = set(factory_exclude_paths())
    return sorted(
        name for name in _shipped_roots(root)
        if classify_root(name, satellite_paths=satellite_paths) == "unclassified"
    )


def _load_map() -> dict[str, Any]:
    if yaml is None:
        raise RuntimeError("PyYAML required: pip install pyyaml")
    if not MAP_PATH.is_file():
        raise FileNotFoundError(MAP_PATH)
    return yaml.safe_load(MAP_PATH.read_text(encoding="utf-8")) or {}


def satellite_export_paths() -> list[str]:
    """Monorepo paths that belong in separate GitHub repos (not in factory)."""
    data = _load_map()
    paths: list[str] = []
    for sat in data.get("satellites") or []:
        if sat.get("id") == "aicom":
            continue
        # Opt-in dual-publish (rare): keep path on the public factory tree AND
        # mirror as a satellite. Prefer dedicated satellite repos instead.
        if sat.get("keep_on_factory"):
            continue
        for p in sat.get("paths") or []:
            if p == "plugins:plugins":
                paths.append("plugins")
            elif isinstance(p, str) and p.startswith("plugins:"):
                paths.append(p.split(":", 1)[1])
            elif p == ".":
                continue
            else:
                paths.append(str(p).rstrip("/"))
        for extra in (sat.get("export_layout") or {}).get("extra") or []:
            if isinstance(extra, dict) and extra.get("from"):
                paths.append(str(extra["from"]).rstrip("/"))
    seen: set[str] = set()
    out: list[str] = []
    for p in paths:
        if p not in seen:
            seen.add(p)
            out.append(p)
    return sorted(out)


def satellite_path_to_repo() -> dict[str, str]:
    """Monorepo path → the GitHub repo that publishes it.

    A doc that links to `../gaia/docs/…` 404s on the factory mirror, which strips
    gaia/; the link has to point at alexar76/gaia instead. Deriving the mapping here
    means a new satellite is link-fixable the moment it is registered in the map —
    the hand-maintained copy in fix_whitepaper_satellite_links.py had drifted to 15
    of 30+ satellites, so 22 docs stayed unfixable.
    """
    data = _load_map()
    out: dict[str, str] = {}
    for sat in data.get("satellites") or []:
        repo = sat.get("repo")
        if not repo or sat.get("id") == "aicom" or sat.get("keep_on_factory"):
            continue
        for p in sat.get("paths") or []:
            if not isinstance(p, str) or p == ".":
                continue
            path = p.split(":", 1)[1] if p.startswith("plugins:") else p
            out.setdefault(path.rstrip("/"), str(repo))
    # Vendored paths (logos ships oracles/core, aimarket-plugins ships a hub plugin)
    # must not steal links: a link into oracles/core belongs to alexar76/oracles, the
    # repo that owns the folder, not to the satellite that happens to embed a copy.
    owned = set(out)
    return {
        path: repo
        for path, repo in out.items()
        if not any(path != other and path.startswith(other + "/") for other in owned)
    }


def factory_exclude_paths() -> list[str]:
    """Paths stripped from aicom factory remote."""
    data = _load_map()
    explicit: list[str] = []
    for sat in data.get("satellites") or []:
        if sat.get("id") == "aicom":
            explicit.extend(str(p).rstrip("/") for p in sat.get("exclude_paths") or [])
            break
    return sorted(dict.fromkeys([*explicit, *satellite_export_paths()]))


def factory_local_exclude_paths() -> list[str]:
    return list(FACTORY_LOCAL_EXCLUDES)


# Public artifact trees that stay on the trimmed factory after artifacts/* is excluded.
FACTORY_ARTIFACT_KEEP = ("artifacts/kaggle-histor",)


def _factory_artifact_kept(rel: str) -> bool:
    return any(rel == keep or rel.startswith(keep + "/") for keep in FACTORY_ARTIFACT_KEEP)


def purge_factory_local_paths(tree: Path) -> list[str]:
    """Remove excluded material already present in a reused export or mirror clone.

    rsync --exclude protects new copies, but leaves old excluded files in place.
    Expand policy globs without traversing symlinks outside the candidate tree.
    """
    tree = tree.resolve()
    workspace = MAP_PATH.parent.parent.resolve()
    if tree == workspace or tree in workspace.parents:
        raise ValueError("refusing to purge the workspace or one of its parent directories")
    removed: list[str] = []
    for pattern in factory_local_exclude_paths():
        if Path(pattern).is_absolute() or ".." in Path(pattern).parts or ".git" in Path(pattern).parts:
            raise ValueError("unsafe factory exclusion pattern")
        for path in sorted(tree.glob(pattern)):
            if not path.parent.resolve().is_relative_to(tree):
                raise ValueError("factory exclusion traverses a symlink outside the candidate tree")
            rel = path.relative_to(tree).as_posix()
            if _factory_artifact_kept(rel):
                continue
            if path.is_symlink() or path.is_file():
                path.unlink()
            elif path.is_dir():
                shutil.rmtree(path)
            else:
                continue
            removed.append(rel)
    return removed


# ── Records about a seller who reviews what is published about them ──────────────────────────
#
# A seller in scripts/seller_review_registry.json asked to see every text that names their
# services next to a number before it is published. The blog is gated by seller_review.py; this
# is the same promise for the public repository: a file that names such a seller ships only if
# it is listed here with the reason, and anything else stops the publish.

SELLER_REGISTRY_PATH = MAP_PATH.parent / "seller_review_registry.json"

#: Files that name a registered seller and may be public: path pattern -> why.
SELLER_NAMED_PUBLIC: dict[str, str] = {
    "scripts/seller_review_registry.json": "the gate's own registry: who asked, in their public words",
    "scripts/aicom_publish_config.py": "this list",
    "scripts/seller_review.py": "the gate",
    "tests/test_seller_review.py": "the gate's tests",
    "tests/test_aicom_factory_publish.py": "this check's tests",
    "okx-a2mcp/src/web/review.js": "the review page's code",
    "okx-a2mcp/test/review.test.js": "the review page's tests",
    "artifacts/seller-review-2026-11-14/README.md": "how the gate was built; quotes the seller's public comment only",
    "CHANGELOG.md": "the parser fix of 11 November 2026, as released",
    "artifacts/hub-*/tree/app/aimarket_hub/observed_sellers.py":
        "copies of the hub's released source: a comment names the document shape first seen there",
    "hestia-agents/tests/test_x402_seller.py": "test vectors built from public 402 answers",
    "hestia-agents/tests/x402_preflight_vectors.json": "test vectors built from public 402 answers",
    "hestia-agents/tests/x402_seller_vectors.json": "test vectors built from public 402 answers",
    "artifacts/hub-cmc-receipt-2026-11-13/public-postdeploy.json": "a copy of what the hub's public listing served",
    "artifacts/hub-external-directory-2026-11-13/prepare.log": "a copy of what the hub's public listing served",
    "artifacts/hub-external-directory-2026-11-13/public-postdeploy.json":
        "a copy of what the hub's public listing served",
    "artifacts/hub-x402-observer-2026-11-13/public-postdeploy.json": "a copy of what the hub's public listing served",
    "artifacts/publisher-worker-and-debian-2026-11-13/catalogue-comparison.json":
        "rows of the hub's public listing among all its routes",
    "artifacts/a2a-card-signatures-2026-11-21/cards-found-2026-11-21.json": "one row of a public crawl",
    "artifacts/ecosystem-chains-2026-10-28/components/issue-candidates.json": "one row of a public crawl",
    "artifacts/histor-studies-2026-12/s9_hosting/hosts.txt": "one host among those a public crawl read",
    "artifacts/peer-xcheck-legion-atpp-2026-11-02/atpp/compare.json": "rows of a public crawl",
    "artifacts/peer-xcheck-legion-atpp-2026-11-02/legion/compare.json": "rows of a public crawl",
    "artifacts/peer-xcheck-legion-atpp-2026-11-02/sample.jsonl": "rows of a public crawl",
    "artifacts/protocol-revision-study-2026-12-24/run/targets.tsv": "rows of a public crawl",
    "artifacts/warden-security-2026-11-07/inventory/public-inventory.csv": "rows of a public crawl",
    "artifacts/warden-security-2026-11-07/inventory/public-inventory.json": "rows of a public crawl",
    "docs/evidence/x402-aggregate-comparison-2026-11-11/README.md":
        "a pilot on synthetic fixtures; links the public thread and says the review is pending",
}


def seller_record_names() -> dict[str, list[str]]:
    """Seller id -> the lower-case names that identify them in a record (``record_names``)."""
    import json

    sellers = json.loads(SELLER_REGISTRY_PATH.read_text(encoding="utf-8"))["sellers"]
    names: dict[str, list[str]] = {}
    for seller_id, seller in sellers.items():
        wanted = [str(n).strip().lower() for n in seller.get("record_names") or [] if str(n).strip()]
        if not wanted:
            raise ValueError(f"seller {seller_id} has no record_names in {SELLER_REGISTRY_PATH.name}")
        names[seller_id] = wanted
    return names


# Generated encyclopedia HTML inlines screenshots as data: URIs. Those payloads are
# image bytes, not a published record; a seller-name spelling inside them is noise.
# Visible text around the URI is still scanned. The factory clone also carries the
# gitignored render output, which git add -A does not commit.
_DATA_URI_BASE64 = re.compile(rb"data:[^;\"'\s]+;base64,[A-Za-z0-9+/=\r\n]+", re.I)
_SELLER_SCAN_WHOLE_FILE = 64 << 20


def _bytes_for_seller_scan(data: bytes) -> bytes:
    return _DATA_URI_BASE64.sub(b"data:stripped;base64,", data)


def _file_names_any(path: Path, needles: list[bytes]) -> bool:
    """Whether the file's bytes hold one of the lower-case needles, read in pieces."""
    keep = max(len(n) for n in needles) - 1
    tail = b""
    try:
        size = path.stat().st_size
        if size <= _SELLER_SCAN_WHOLE_FILE:
            data = _bytes_for_seller_scan(path.read_bytes()).lower()
            return any(n in data for n in needles)
        with path.open("rb") as fh:
            while chunk := fh.read(1 << 20):
                window = (tail + chunk).lower()
                if any(n in window for n in needles):
                    return True
                tail = window[-keep:] if keep else b""
    except OSError:
        return True  # a file that cannot be read is not known to be clean
    return False


def seller_named_files(tree: Path) -> list[tuple[str, str]]:
    """``(relative path, seller id)`` for each file under *tree* whose path or bytes name a
    registered seller. ``.git`` is not read; a symlink is judged by its own name only."""
    tree = tree.resolve()
    names = seller_record_names()
    found: list[tuple[str, str]] = []
    for root, dirs, files in os.walk(tree):
        dirs[:] = sorted(d for d in dirs if d != ".git" and not (Path(root) / d).is_symlink())
        for name in sorted(files):
            path = Path(root) / name
            rel = path.relative_to(tree).as_posix()
            for seller_id, wanted in names.items():
                in_path = any(n in rel.lower() for n in wanted)
                if in_path or (not path.is_symlink() and _file_names_any(path, [n.encode() for n in wanted])):
                    found.append((rel, seller_id))
                    break
    return found


def unreviewed_seller_records(tree: Path) -> list[tuple[str, str]]:
    """The files of *tree* that name a registered seller and are not in SELLER_NAMED_PUBLIC."""
    return [
        (rel, seller_id) for rel, seller_id in seller_named_files(tree)
        if not any(fnmatch.fnmatchcase(rel, pattern) for pattern in SELLER_NAMED_PUBLIC)
    ]


# ── Private correspondence must not reach the public factory ────────────────────────────────
#
# Private review packs stay on Gitea.
# artifacts/* and the seller-name gate now keep that class of file off the trimmed
# tree; this check is the fail-closed backstop. It judges paths, not file bytes, so the
# gate's own tests (which name private-review.txt) can ship. A hit refuses export and push.
# Gitea keeps the monorepo copies.

#: Private review folders, named one by one.
YUTAO_PRIVATE_FACTORY_FOLDERS = (
    "artifacts/hub-delivery-record-yutao-*",
    "artifacts/hub-yutao-route-reconciliation-*",
    "artifacts/hub-probe-ms-2026-11-25",
    "artifacts/hub-observed-priorseal-2026-11-11",
)

#: artifacts/ packs that are private review or correspondence, not public product docs.
ARTIFACT_CORRESPONDENCE_PACKS = (
    *YUTAO_PRIVATE_FACTORY_FOLDERS,
    "artifacts/hub-outside-records-*",
    "artifacts/hub-probe-ms-*",
    "artifacts/hub-observed-priorseal-*",
    "artifacts/seller-review-*",
    "artifacts/*correspondence*",
    "artifacts/*private-review*",
    "artifacts/*private_review*",
    "artifacts/*mailbox-dump*",
    "artifacts/*mailbox_dump*",
)


def _fold_private_name(text: str) -> str:
    return text.lower().replace("_", "-").replace(" ", "-")


def _artifact_pack_name(rel: str) -> str | None:
    parts = rel.split("/")
    if len(parts) >= 2 and parts[0] == "artifacts":
        return parts[1]
    return None


def _pack_matches(pack: str, pattern: str) -> bool:
    pack_pat = pattern.split("/", 1)[1]
    return fnmatch.fnmatchcase(pack, pack_pat)


def private_correspondence_reason(rel: str) -> str | None:
    """Why *rel* is private correspondence, or None if the path may be public."""
    folded = _fold_private_name(rel)
    name = _fold_private_name(Path(rel).name)
    pack = _artifact_pack_name(rel)
    if pack is not None:
        for pattern in YUTAO_PRIVATE_FACTORY_FOLDERS:
            if _pack_matches(pack, pattern):
                return "seller private-review folder"
        for pattern in ARTIFACT_CORRESPONDENCE_PACKS:
            if _pack_matches(pack, pattern):
                return "artifacts review or correspondence pack"
        folded_pack = _fold_private_name(pack)
        if "yutao" in folded_pack:
            return "artifacts review or correspondence pack"
        if "review" in folded_pack and (
            "private" in folded_pack or "seller" in folded_pack
        ):
            return "artifacts review or correspondence pack"
    if "private-review" in folded:
        return "private-review filename or folder"
    if "correspondence" in folded:
        return "correspondence filename or folder"
    if "mailbox-dump" in folded or "mail-dump" in folded:
        return "mailbox dump"
    if name.endswith(".mbox") or name.endswith(".eml"):
        return "mailbox dump"
    return None


def private_correspondence_hits(tree: Path) -> list[tuple[str, str]]:
    """``(relative path, reason)`` for private correspondence still in *tree*.

    ``.git`` is not read. A symlink is judged by its own name only.
    """
    tree = tree.resolve()
    found: list[tuple[str, str]] = []
    seen: set[str] = set()

    def consider(rel: str) -> None:
        if rel in seen:
            return
        reason = private_correspondence_reason(rel)
        if reason:
            seen.add(rel)
            found.append((rel, reason))

    for root, dirs, files in os.walk(tree):
        dirs[:] = sorted(d for d in dirs if d != ".git" and not (Path(root) / d).is_symlink())
        rel_root = Path(root).relative_to(tree).as_posix()
        if rel_root != ".":
            consider(rel_root)
        for name in sorted(dirs):
            rel = name if rel_root == "." else f"{rel_root}/{name}"
            consider(rel)
        for name in sorted(files):
            path = Path(root) / name
            rel = path.relative_to(tree).as_posix()
            consider(rel)
            if path.is_symlink():
                continue
    return found


# ── Letters inside ordinary documents ───────────────────────────────────────────────────────
#
# The path rules above see a file called private-review.txt; they do not see a letter pasted into
# a README. This reads the text documents of a tree that is about to become public, of the factory
# and of every mirror, and refuses it when one holds a letter or a working note about a mail.

#: Letters that may be public. Owner's rule of 2 January 2027: another person's letter goes into our
#: public documents only when the owner asks for it directly. Each entry names that occasion.
LETTERS_PUBLIC = {
    "docs/malware-feed-accuracy.md": "Vulnetix's two letters, printed at Vulnetix's request; confirmed by the owner 2 January 2027",
    "docs/malware-feed-accuracy.??.md": "translations of the same page",
}

_LETTER_SUFFIXES = {".md", ".mdx", ".markdown", ".txt", ".rst", ".adoc", ".html", ".htm"}
#: Data and code are read for a note about a mail only: a greeting there is a test text or a template.
_NOTE_SUFFIXES = {".json", ".yaml", ".yml", ".toml", ".py", ".sh", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".csv"}
_LETTER_MAX_BYTES = 8 << 20
_QUOTE = r"[ \t>*_|]*"
_LETTER_GREETING = re.compile(
    r"^" + _QUOTE + r"(?:(?:Hi|Hello|Dear|Hey)[ ]+(?!(?:there|all|team|everyone|everybody|folks|world|HN|user)\b)"
    r"[^\W\d_][\w.'’-]*(?:[ ][^\W\d_][\w.'’-]*){0,3}"
    r"|(?:Здравствуйте|Добрый день|Привет|Уважаем\w+)[ ,]+[^\W\d_][\w.-]*(?:[ ][^\W\d_][\w.-]*){0,2})[,!:]?[ \t]*\r?$",
    re.M | re.I)
_LETTER_SIGN_OFF = re.compile(
    r"^" + _QUOTE + r"(?:Best|Best regards|Kind regards|Warm regards|Regards|Best wishes|Many thanks|Thanks|Thank you|"
    r"Cheers|Sincerely|С уважением|Спасибо)[,.!]?[ \t]*\r?\n(?:" + _QUOTE + r"\r?\n)?" + _QUOTE
    + r"[^\W\d_][\w.'’-]*(?:[ ][\w.'’-]+){0,3}[ \t]*\r?$", re.M | re.I)
_LETTER_HEADERS = re.compile(
    r"^" + _QUOTE + r"(?:From|От|От кого):[^\n]*@[^\n]*\n(?:[^\n]*\n){0,6}?" + _QUOTE + r"(?:Subject|Тема):", re.M | re.I)
#: Spelled so that no pattern matches its own source here ([ ] is a space).
_LETTER_NOTE = re.compile(
    r"\bowner sends (?:it|this|from|in)\b|\bsends? (?:it )?in the same thread\b|\bprivate e?-?mail\s*[\"“«]|"
    r"\b(?:his|her|their) e?-?mail of \d|\banswered by e?-?mail\b|\bwrote to (?:us|me) by e?-?mail\b|"
    r"\be?-?mail of \d{4}-\d\d-\d\d|\be-?mail to our contact address\b|\b(?:he|she|they) wrote by e?-?mail\b|"
    r"(?:письмо|ответ|черновик)[^\n.;:]{0,40} отправляет владелец|отправляет владелец[ ]с \S+@|ответ\w* письмом|черновик[ ]письма|из (?:личной|частной) переписки", re.I)
#: A greeting and a sign-off this far apart are read as one letter.
_LETTER_SPAN = 12_000


def letter_reason(text: str, *, notes_only: bool = False) -> tuple[int, str] | None:
    """``(line, why)`` when *text* holds a letter or a note about one, else None."""
    def line(at: int) -> int:
        return text.count("\n", 0, at) + 1

    if notes_only:
        m = _LETTER_NOTE.search(text)
        return (line(m.start()), "a working note about a private letter") if m else None
    ends = [m.start() for m in _LETTER_SIGN_OFF.finditer(text)]
    for hello in _LETTER_GREETING.finditer(text):
        if any(hello.end() <= end <= hello.end() + _LETTER_SPAN for end in ends):
            return line(hello.start()), "a letter: greeting by name and a signed closing"
    if (m := _LETTER_HEADERS.search(text)):
        return line(m.start()), "mail headers"
    if (m := _LETTER_NOTE.search(text)):
        return line(m.start()), "a working note about a private letter"
    return None


def letter_hits(tree: Path) -> list[tuple[str, str]]:
    """``(relative path, reason)`` for each document under *tree* with a letter in it, and each data or
    code file with a note about one, that has no entry in LETTERS_PUBLIC. ``.git`` is not read and a symlink is skipped; an unreadable file is a hit."""
    tree = tree.resolve()
    found: list[tuple[str, str]] = []
    for root, dirs, files in os.walk(tree):
        dirs[:] = sorted(d for d in dirs if d != ".git" and not (Path(root) / d).is_symlink())
        for name in sorted(files):
            path = Path(root) / name
            suffix = path.suffix.lower()
            if suffix not in _LETTER_SUFFIXES | _NOTE_SUFFIXES or path.is_symlink():
                continue
            rel = path.relative_to(tree).as_posix()
            if any(fnmatch.fnmatchcase(rel, pattern) for pattern in LETTERS_PUBLIC):
                continue
            try:
                with path.open("rb") as fh:
                    text = fh.read(_LETTER_MAX_BYTES).decode("utf-8", "replace")
            except OSError:
                found.append((rel, "cannot be read"))
                continue
            if path.suffix.lower() in {".html", ".htm"}:
                text = re.sub(r"<(?:br|/p|/div|/li)[^>]*>", "\n", text, flags=re.I)
                text = re.sub(r"<[^>]{0,2000}>", "", text)
            if (why := letter_reason(text, notes_only=suffix in _NOTE_SUFFIXES)):
                found.append((f"{rel}:{why[0]}", why[1]))
    return found


SATELLITE_PUBLIC_FILES = {".env.example", "quality-public-key.pem", "_signing_key_storage.py"}

# Exact public verification material that a satellite must ship (paths relative to the
# satellite root). verify_mirror_secrets.sh re-checks path, header and absence of private blocks.
SATELLITE_PUBLIC_PATHS = {
    "dynamis": {
        "clients/agent/release-public.pem",
        "server/dynamis_server/attest_roots/amd-Genoa.pem",
        "server/dynamis_server/attest_roots/amd-Milan.pem",
        "server/dynamis_server/attest_roots/amd-Turin.pem",
    },
}


def satellite_exclude_paths(satellite_id: str) -> list[str]:
    for satellite in _load_map().get("satellites", []):
        if satellite["id"] == satellite_id and satellite_id != "aicom":
            return [*DEFAULT_RSYNC_EXCLUDES, *(satellite.get("exclude_paths") or [])]
    raise ValueError(f"unknown satellite: {satellite_id}")


def _rsync_pattern(pattern: str) -> re.Pattern[str]:
    """Compile rsync path globs: * cannot cross /; ** can. Basenames match anywhere."""
    pattern = pattern.rstrip("/")
    anchored = pattern.startswith("/") or "/" in pattern
    pattern = pattern.lstrip("/")
    if not pattern or ".." in Path(pattern).parts:
        raise ValueError("unsafe satellite exclusion pattern")
    out = "^" if anchored else r"(?:^|/)"
    i = 0
    while i < len(pattern):
        char = pattern[i]
        if pattern[i:i + 3] == "**/":
            out += "(?:.*/)?"
            i += 3
        elif pattern[i:i + 2] == "**":
            out += ".*"
            i += 2
        elif char == "*":
            out += "[^/]*"
            i += 1
        elif char == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(char)
            i += 1
    return re.compile(out + "$")


def purge_satellite_paths(tree: Path, satellite_id: str) -> list[str]:
    """Apply export filters to stale/copied files too, without following symlinks."""
    tree = tree.resolve(strict=True)
    workspace = MAP_PATH.parent.parent.resolve()
    if tree == workspace or tree in workspace.parents:
        raise ValueError("refusing to purge the workspace or one of its parent directories")
    patterns = [_rsync_pattern(p) for p in satellite_exclude_paths(satellite_id) if p != ".git"]
    removed: list[str] = []
    for parent, dirs, files in os.walk(tree, topdown=True, followlinks=False):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in [*dirs, *files]:
            path = Path(parent) / name
            rel = path.relative_to(tree).as_posix()
            # Warden restores this exact blob from the live tip after source rsync.
            # Its map exclusion prevents source edits, not preservation of that blob.
            if satellite_id == "warden" and rel == ".github/workflows/publish-mcp-registry.yml":
                continue
            if name in SATELLITE_PUBLIC_FILES and not path.is_dir():
                continue
            if rel in SATELLITE_PUBLIC_PATHS.get(satellite_id, ()) and path.is_file():
                continue
            if not any(pattern.search(rel) for pattern in patterns):
                continue
            if path.is_symlink() or path.is_file():
                path.unlink()
            elif path.is_dir():
                shutil.rmtree(path)
                dirs.remove(name)
            removed.append(rel)
    return sorted(removed)


def factory_submodule_paths() -> list[str]:
    return []


def rsync_exclude_args() -> list[str]:
    args: list[str] = []
    # rsync uses the first matching rule. Keep the public notebook before artifacts/*.
    for keep in FACTORY_ARTIFACT_KEEP:
        args.extend(["--include", f"/{keep}/"])
        args.extend(["--include", f"/{keep}/**"])
    for p in DEFAULT_RSYNC_EXCLUDES:
        args.extend(["--exclude", p])
    for p in factory_local_exclude_paths():
        args.extend(["--exclude", p])
    for p in factory_submodule_paths():
        args.extend(["--exclude", f"{p}/"])
    for p in factory_exclude_paths():
        args.extend(["--exclude", f"/{p}/"])
    return args


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list-excludes"
    if cmd == "list-excludes":
        for p in factory_exclude_paths():
            print(p)
        return 0
    if cmd == "list-rsync-excludes":
        # Consumed by scripts/mirror_satellites.sh. One pattern per line, no shell quoting:
        # the caller reads them into an array, so globs must NOT be expanded here.
        for p in DEFAULT_RSYNC_EXCLUDES:
            print(p)
        return 0
    if cmd == "list-local-excludes":
        for p in factory_local_exclude_paths():
            print(p)
        return 0
    if cmd == "purge-local-excludes":
        if len(sys.argv) != 3:
            raise SystemExit("usage: aicom_publish_config.py purge-local-excludes <candidate-tree>")
        for path in purge_factory_local_paths(Path(sys.argv[2])):
            print(f"purged internal export path: {path}")
        return 0
    if cmd == "purge-satellite-excludes":
        if len(sys.argv) != 4:
            raise SystemExit("usage: aicom_publish_config.py purge-satellite-excludes <tree> <id>")
        for path in purge_satellite_paths(Path(sys.argv[2]), sys.argv[3]):
            print(f"purged satellite export path: {path}")
        return 0
    if cmd == "list-submodules":
        for p in factory_submodule_paths():
            print(p)
        return 0
    if cmd == "check-roots":
        stray = check_roots()
        if stray:
            print("unclassified repo roots — add each to an exclude list, to satellite-map.yaml, "
                  "or to PUBLIC_FACTORY_ROOTS:", file=sys.stderr)
            for name in stray:
                print(f"  {name}", file=sys.stderr)
            return 4
        print("all tracked repo roots are classified")
        return 0
    if cmd == "rsync-args":
        for arg in rsync_exclude_args():
            print(arg)
        return 0
    if cmd == "check-seller-records":
        if len(sys.argv) != 3:
            raise SystemExit("usage: aicom_publish_config.py check-seller-records <candidate-tree>")
        stray = unreviewed_seller_records(Path(sys.argv[2]))
        if stray:
            print("records that name a seller who reviews what is published about them "
                  "(scripts/seller_review_registry.json) — refusing to publish:", file=sys.stderr)
            for rel, seller_id in stray:
                print(f"  {rel}  [{seller_id}]", file=sys.stderr)
            print("Keep each on Gitea (add its folder to FACTORY_LOCAL_EXCLUDES) or, when it holds nothing "
                  "the seller has not seen, list it in SELLER_NAMED_PUBLIC with the reason.", file=sys.stderr)
            return 5
        print("no unreviewed record about a registered seller in the tree")
        return 0
    if cmd == "check-private-correspondence":
        if len(sys.argv) != 3:
            raise SystemExit("usage: aicom_publish_config.py check-private-correspondence <candidate-tree>")
        hits = [*private_correspondence_hits(Path(sys.argv[2])), *letter_hits(Path(sys.argv[2]))]
        if hits:
            print("private correspondence or seller private-review material in the tree "
                  "— refusing to publish:", file=sys.stderr)
            for rel, reason in hits:
                print(f"  {rel}  [{reason}]", file=sys.stderr)
            print("Keep each on Gitea. Do not copy private-review.txt, correspondence, mailbox "
                  "dumps or seller review packs onto GitHub. A letter may be public only when the "
                  "owner asked for it directly; then add the file to LETTERS_PUBLIC with that reason.",
                  file=sys.stderr)
            return 6
        print("no private correspondence or seller private-review material in the tree")
        return 0
    print(f"unknown command: {cmd}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
