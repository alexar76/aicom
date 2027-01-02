#!/usr/bin/env bash
# =============================================================================
# mirror_satellites.sh — Export one or all satellites from aicom monorepo
# to their GitHub repos, applying per-satellite layout transforms.
#
# Source of truth: scripts/satellite-map.yaml
# Offline audit (no remote operations): scripts/audit_satellite_exports.py
#
# Usage:
#   ./scripts/mirror_satellites.sh                          # all satellites
#   ./scripts/mirror_satellites.sh aimarket-desktop         # single satellite
#   ./scripts/mirror_satellites.sh --dry-run                # preview only
#   ./scripts/mirror_satellites.sh --satellite acex         # single via flag
#   ./scripts/mirror_satellites.sh --no-push                # commit locally, don't push
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

# ── Defaults ────────────────────────────────────────────────────────────────
GITHUB_ORG="${SATELLITE_GITHUB_ORG:-alexar76}"
GITHUB_HOST="${SATELLITE_GITHUB_HOST:-github.com}"
BRANCH="${SATELLITE_BRANCH:-main}"
DRY_RUN=0
NO_PUSH=0
PUSH_ONLY="${AICOM_MIRROR_PUSH_ONLY:-0}"
SINGLE_SATELLITE=""
WORKDIR=""
KEEP_WORKDIR=0

# ── Python helpers ──────────────────────────────────────────────────────────
# AICOM_ROOT, not a relative path. This read used to be
# Path("scripts/satellite-map.yaml"), resolved against the CURRENT directory —
# and _commit_and_push cd'd into the satellite clone and never came back, so
# every call after the first satellite looked for the map inside that clone.
# There it either did not exist (a traceback, and an EMPTY result) or, worse,
# DID exist because line ~307 copies the map into the clone — in which case the
# read silently succeeded against the wrong file.
#
# The empty result was the dangerous half: callers assign it to extra_excludes,
# the per-satellite list of paths that must NOT be published (helios's
# client_secret.json, skopos's servers.yaml and agent.yaml, argus's
# argus.config.json). An empty list is a valid-looking list.
#
# _commit_and_push now runs in a subshell so the cd cannot leak, but this stays
# anchored regardless: one fix removes the symptom, the other removes the class,
# and a path that only works from one directory is a trap for the next caller.
_python_map() {
  AICOM_ROOT="$ROOT" python3 - "$@" <<'PYEOF'
import os, sys, json, yaml
from pathlib import Path

_map_path = Path(os.environ["AICOM_ROOT"]) / "scripts" / "satellite-map.yaml"
if not _map_path.is_file():
    sys.exit(f"satellite-map.yaml not found at {_map_path} — is AICOM_ROOT wrong?")
MAP = yaml.safe_load(_map_path.read_text(encoding="utf-8"))
cmd = sys.argv[1]

if cmd == "list-ids":
    for s in MAP.get("satellites", []):
        if s.get("optional") or s.get("factory_embedded"):
            continue
        # Intent-only map entries stay off GitHub until flipped after first mirror.
        if s.get("github_published") is False:
            continue
        print(s["id"])
elif cmd == "list-all-ids":
    for s in MAP.get("satellites", []):
        tags = []
        if s.get("optional"):
            tags.append("optional")
        if s.get("github_published") is False:
            tags.append("unpublished")
        suffix = f" ({', '.join(tags)})" if tags else ""
        print(f"{s['id']}{suffix}")
elif cmd == "get":
    sid = sys.argv[2]
    for s in MAP.get("satellites", []):
        if s["id"] == sid:
            print(json.dumps(s))
            raise SystemExit(0)
    print(f"ERROR: unknown satellite {sid}", file=sys.stderr)
    raise SystemExit(1)
elif cmd == "exclude-paths":
    sid = sys.argv[2]
    for s in MAP.get("satellites", []):
        if s["id"] == sid:
            print(" ".join(str(p) for p in (s.get("exclude_paths") or [])))
            raise SystemExit(0)
    print(f"ERROR: unknown satellite {sid}", file=sys.stderr)
    raise SystemExit(1)
elif cmd == "org":
    print(MAP.get("org", "alexar76"))
elif cmd == "desktop-skus":
    di = Path("desktop-integrations")
    if not di.is_dir():
        print("", end="")
        raise SystemExit(0)
    # SKU slugs from desktop_sku_manifest.py
    try:
        sys.path.insert(0, str(Path("scripts").resolve()))
        from desktop_sku_manifest import MANIFEST
        print(" ".join(MANIFEST.keys()))
    except ImportError:
        skus = [
            d.name for d in sorted(di.iterdir())
            if d.is_dir() and d.name not in ("packages",)
            and not d.name.startswith(".")
        ]
        print(" ".join(skus))
PYEOF
}

# ── CLI parsing ─────────────────────────────────────────────────────────────
usage() {
  cat <<'EOF'
mirror_satellites.sh — export satellites from aicom monorepo → GitHub repos

Usage:
  ./scripts/mirror_satellites.sh [OPTIONS] [SATELLITE_ID]

  Without SATELLITE_ID, mirrors ALL non-optional satellites, then the profile README
  (alexar76/alexar76; MIRROR_SKIP_PROFILE=1 leaves it out).
  With SATELLITE_ID, mirrors only that one (for CI matrix use).

Options:
  --dry-run        Preview exports without modifying anything
  --no-push        Commit locally in temp clone but do not push
  --satellite ID   Mirror single satellite by id
  --branch NAME    Target branch (default: main)
  --keep-workdir   Keep temp workdir for inspection
  -h, --help       This help

Environment:
  SATELLITE_GITHUB_ORG    GitHub org/user (default: alexar76)
  SATELLITE_GITHUB_HOST   GitHub host (default: github.com)
  SATELLITE_BRANCH        Target branch (default: main)
  GH_PAT / GITHUB_TOKEN   GitHub Personal Access Token for auth
EOF
}

if [[ "${AICOM_MIRROR_LIBRARY_ONLY:-0}" != "1" ]]; then
while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)      DRY_RUN=1; shift ;;
    --no-push)      NO_PUSH=1; shift ;;
    --satellite)    SINGLE_SATELLITE="${2:-}"; shift 2 ;;
    --branch)       BRANCH="${2:-}"; shift 2 ;;
    --keep-workdir) KEEP_WORKDIR=1; shift ;;
    -h|--help)      usage; exit 0 ;;
    --*)            echo "unknown option: $1" >&2; usage; exit 1 ;;
    *)              SINGLE_SATELLITE="$1"; shift ;;
  esac
done

# ── Auth setup ──────────────────────────────────────────────────────────────
TOKEN="${GH_PAT:-${GITHUB_TOKEN:-}}"
if [[ -z "$TOKEN" ]]; then
  _origin_url="$(git remote get-url origin 2>/dev/null || true)"
  if [[ "$_origin_url" =~ https://[^:/]+:([^@]+)@ ]]; then
    TOKEN="${BASH_REMATCH[1]}"
  fi
  unset _origin_url
fi

if [[ -z "$TOKEN" && "$DRY_RUN" -eq 0 ]]; then
  echo "⚠️  GH_PAT / GITHUB_TOKEN not set — will attempt unauthenticated git push"
  echo "   Set GH_PAT or GITHUB_TOKEN in environment for authenticated pushes."
fi

export AICOM_MIRROR_GH_TOKEN="$TOKEN"
fi  # CLI/auth are intentionally absent when loaded by the offline exporter.

satellite_remote_url() {
  local repo="$1"
  echo "https://${GITHUB_HOST}/${GITHUB_ORG}/${repo}.git"
}

git_auth() {
  if [[ -n "${AICOM_MIRROR_GH_TOKEN:-}" ]]; then
    local auth_header="AUTHORIZATION: basic $(printf 'x-access-token:%s' "$AICOM_MIRROR_GH_TOKEN" | base64 | tr -d '\n')"
    GIT_CONFIG_COUNT=1 \
    GIT_CONFIG_KEY_0=http.extraHeader \
    GIT_CONFIG_VALUE_0="$auth_header" \
    git "$@"
  else
    git "$@"
  fi
}

# Preview and push-only runs work against existing repositories via Git.
_satellite_admin_allowed() {
  [[ "$DRY_RUN" -eq 0 && "$NO_PUSH" -eq 0 && "$PUSH_ONLY" -eq 0 ]]
}

_ensure_satellite_repo() {
  _satellite_admin_allowed || return 0
  python3 "$ROOT/scripts/ensure_github_repo.py" "$@"
}

# Why a mirror push was refused, from what GitHub answered. A refusal is not always the remote moving
# ahead: on 2026-10-27 push protection refused alexar76/warden over a synthetic test key, and the old
# message sent the operator to reverse-import a PR that did not exist.
_explain_push_failure() {  # _explain_push_failure OUTPUT SAT_ID live|squash
  local out="$1" sat_id="$2" mode="$3"
  if grep -q -E "GH013|Push cannot contain secrets|push protection" <<<"$out"; then
    echo "  ⛔ GitHub push protection refused the push: a secret-shaped string (path and commit above)."
    echo "     Do NOT use the unblock URL. A real key: revoke and rotate it first. A synthetic test value:"
    echo "     build it from parts in the monorepo (as warden/test/flow-guard-*.test.ts do), commit, push to"
    echo "     Gitea, then re-run this sync: the next export is a new commit without the string."
  elif [[ "$mode" == "live" ]] && grep -q -E "non-fast-forward|fetch first" <<<"$out"; then
    echo "  ⚠️  Push rejected: the remote advanced (likely a just-merged PR). Do NOT --force. Reverse-import, then retry:"
    echo "         ./scripts/import_satellite_pr.sh ${sat_id}"
  else
    echo "  ⚠️  Push failed (GitHub's answer is above) — check GH_PAT/GITHUB_TOKEN permissions"
  fi
}

# ── Workdir setup ───────────────────────────────────────────────────────────
if [[ "$DRY_RUN" -eq 0 && "${AICOM_MIRROR_LIBRARY_ONLY:-0}" != "1" ]]; then
  WORKDIR="$(mktemp -d)"
  if [[ "$KEEP_WORKDIR" -eq 0 ]]; then
    trap 'rm -rf "$WORKDIR"' EXIT
  else
    echo "Workdir: $WORKDIR (kept for inspection)"
  fi
fi

# ═══════════════════════════════════════════════════════════════════════════
#  Satellite-specific export functions
# ═══════════════════════════════════════════════════════════════════════════

# The canonical filters precede caller options: rsync uses the first matching rule.
# These public source files have content checks in verify_structured_secrets.py.
_satellite_rsync() {
  local policy pat
  policy="$(python3 "$ROOT/scripts/aicom_publish_config.py" list-rsync-excludes)" || return 1
  local -a filters=(--include '.env.example' --include 'quality-public-key.pem' --include '_signing_key_storage.py')
  # dynamis public verification material (release public key, AMD SEV-SNP root certs).
  # Anchored to the dynamis export root; verify_mirror_secrets.sh checks header and path.
  filters+=(--include '/clients/agent/release-public.pem' --include '/server/dynamis_server/attest_roots/amd-Genoa.pem' --include '/server/dynamis_server/attest_roots/amd-Milan.pem' --include '/server/dynamis_server/attest_roots/amd-Turin.pem')
  local count=0
  while IFS= read -r pat; do
    [[ -n "$pat" ]] || continue
    filters+=(--exclude "$pat")
    count=$((count + 1))
  done <<< "$policy"
  (( count >= 20 )) || { echo "canonical satellite filters missing" >&2; return 1; }
  command rsync "${filters[@]}" "$@"
}

export_simple() {
  # Generic export: rsync monorepo path → satellite root
  local sat_id="$1"
  local src_rel="$2"
  local repo="$3"
  local license="$4"
  local extra_excludes="${5:-}"

  local src="$ROOT/$src_rel"
  local remote_url
  remote_url="$(satellite_remote_url "$repo")"

  echo ""
  echo "━━━ ${sat_id} ━━━"
  echo "  Source:  $src_rel"
  echo "  Remote:  ${GITHUB_HOST}/${GITHUB_ORG}/${repo}"

  [[ -d "$src" ]] || { echo "  ⚠️  SKIP: source missing: $src"; return 1; }

  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "  [dry-run] would rsync $src_rel/ → $repo/"
    return 0
  fi

  local desc=""
  desc="$(python3 - <<PY
import yaml
from pathlib import Path
m = yaml.safe_load(Path("${ROOT}/scripts/satellite-map.yaml").read_text(encoding="utf-8"))
for s in m.get("satellites") or []:
    if s.get("id") == "${sat_id}":
        print(s.get("description") or "")
        break
PY
)"
  _ensure_satellite_repo "$GITHUB_ORG" "$repo" "$desc" || return 1

  local clone="$WORKDIR/${repo}"

  # Clone or init
  if git_auth ls-remote "$remote_url" "refs/heads/$BRANCH" &>/dev/null; then
    git_auth clone --depth 1 --branch "$BRANCH" "$remote_url" "$clone" 2>/dev/null || {
      git_auth clone --depth 1 "$remote_url" "$clone"
      (cd "$clone" && git checkout -B "$BRANCH" 2>/dev/null || git checkout -b "$BRANCH")
    }
  else
    mkdir -p "$clone"
    (cd "$clone" && git init && git checkout -b "$BRANCH")
    echo "  ℹ️  Remote repo not found — initializing fresh"
  fi

  # Clean existing files (preserve .git)
  find "$clone" -mindepth 1 -not -name '.git' -not -path '*/.git/*' -exec rm -rf {} + 2>/dev/null || true

  # Build rsync exclude args
  local rsync_args=(-a)
  # VCS/build/cache + secrets. Secret patterns are excluded regardless of
  # per-satellite config so local secrets never reach a public mirror
  # (rsync copies the working tree, so .gitignore does NOT protect it).
  # Keep aligned with scripts/aicom_publish_config.py.
  # Keep documented dotenv templates (.env.example) — the broad .env.* rule would
  # otherwise strip them and break satellite CI / scaffold templates.
  rsync_args+=(--include ".env.example")
  # The release-quality verify key is public; verify_mirror_secrets.sh checks its header.
  rsync_args+=(--include "quality-public-key.pem")
  # Read the ONE canonical list rather than keeping a copy. The copy that used to live here
  # had drifted 21 patterns behind scripts/aicom_publish_config.py — missing `*_key`,
  # `conductor_key`, `*_ed25519` and `session_secret` among them — so this path would have
  # rsynced key material that the factory publish path excluded. A public mirror already
  # leaked a real key once through exactly this mechanism.
  local -a base_excludes=()
  while IFS= read -r pat; do
    [[ -n "$pat" ]] && base_excludes+=("$pat")
  done < <(python3 "$ROOT/scripts/aicom_publish_config.py" list-rsync-excludes)
  # Fail closed. An empty list would rsync .git, .env and every *.key into a public repo,
  # so a broken interpreter must stop the mirror, not silently widen it.
  if (( ${#base_excludes[@]} < 20 )); then
    echo "refusing to mirror: expected the canonical rsync exclude list, got ${#base_excludes[@]} patterns" >&2
    return 1
  fi
  for pat in "${base_excludes[@]}"; do
    rsync_args+=(--exclude "$pat")
  done
  if [[ -n "$extra_excludes" ]]; then
    IFS=' ' read -ra EXTRA <<< "$extra_excludes"
    for e in "${EXTRA[@]}"; do
      rsync_args+=(--exclude "$e")
    done
  fi

  _satellite_rsync "${rsync_args[@]}" "$src/" "$clone/" || return 1

  python3 "$ROOT/scripts/aicom_publish_config.py" purge-satellite-excludes "$clone" "$sat_id" || return 1
  bash "$ROOT/scripts/purge_mirror_runtime_artifacts.sh" "$clone"
  bash "$ROOT/scripts/verify_mirror_secrets.sh" "$clone"

  _copy_governance "$clone" "$license" "$repo" "${sat_id}"
  _copy_github_templates "$clone"

  _inject_mirror_banner "$clone" "$sat_id" "$repo"
  if [[ -f "$src/docs/badges/coverage.svg" ]]; then
    _copy_badge_tooling "$clone" "$src/docs/badges/coverage.svg"
  fi
  _inject_readme_badges "$sat_id" "$clone"

  _post_rsync_satellite_hook "$sat_id" "$clone" "$repo" || return 1

  _commit_and_push "$clone" "$sat_id" "$remote_url" "$repo" "$license" || return 1

  _post_push_satellite_hook "$sat_id" "$clone" "$repo"
}

_mirror_attested_memory_apps() {
  # apps/<name> = the product shells built on the Attested Memory Hub, from the map's
  # export_layout.extra. Same canonical excludes and the same secret check as the root
  # rsync; every failure exits the whole run (errexit is off when a caller uses `||`,
  # and a half-checked public tree must never reach the push).
  local clone="$1"
  local -a args=(-a --include ".env.example")
  local pat
  while IFS= read -r pat; do
    [[ -n "$pat" ]] && args+=(--exclude "$pat")
  done < <(python3 "$ROOT/scripts/aicom_publish_config.py" list-rsync-excludes)
  if (( ${#args[@]} < 43 )); then
    echo "refusing to mirror attested-memory apps: canonical rsync exclude list missing" >&2
    exit 1
  fi
  local extra_excludes
  extra_excludes="$(_python_map exclude-paths attested-memory)"
  local -a extra=()
  IFS=' ' read -ra extra <<< "$extra_excludes"   # read, not $(…): '*.sqlite3' must not glob
  for pat in "${extra[@]}"; do
    args+=(--exclude "$pat")
  done
  local pairs
  pairs="$(python3 - "$ROOT/scripts/satellite-map.yaml" <<'PY'
import sys, yaml
m = yaml.safe_load(open(sys.argv[1], encoding="utf-8"))
s = next(x for x in m["satellites"] if x.get("id") == "attested-memory")
for e in (s.get("export_layout") or {}).get("extra") or []:
    print(f"{e['from']} {e['to']}")
PY
)" || { echo "attested-memory: cannot read export_layout.extra" >&2; exit 1; }
  [[ -n "$pairs" ]] || { echo "attested-memory: export_layout.extra is empty" >&2; exit 1; }
  local from to
  while read -r from to; do
    [[ -d "$ROOT/$from" ]] || { echo "attested-memory: missing $from" >&2; exit 1; }
    mkdir -p "$clone/$to"
    _satellite_rsync "${args[@]}" "$ROOT/$from/" "$clone/$to/" || { echo "attested-memory: rsync $from failed" >&2; exit 1; }
  done <<< "$pairs"
  bash "$ROOT/scripts/purge_mirror_runtime_artifacts.sh" "$clone" || exit 1
  bash "$ROOT/scripts/verify_mirror_secrets.sh" "$clone" || { echo "attested-memory: secret check failed — nothing pushed" >&2; exit 1; }
}

_post_push_satellite_hook() {
  # Pages is dispatched AFTER the push, not before it. It used to run inside
  # _post_rsync_satellite_hook, which fires while the clone is still local — so
  # the workflow deployed the PREVIOUS contents and, whenever the push-triggered
  # run did not fire (a force-push replacing history can evaluate its `paths`
  # filter as no-match), the landing stayed one deploy behind indefinitely. That
  # is exactly how logos published a hero whose 3D could never load: the fix was
  # on main and Pages kept serving the file from before it.
  local sat_id="$1"
  local clone="$2"
  local repo="$3"

  _satellite_admin_allowed || return 0
  [[ -f "$clone/docs/landing/index.html" || -f "$clone/index.html" ]] || return 0

  python3 "$ROOT/scripts/ensure_github_pages.py" "$GITHUB_ORG" "$repo" --dispatch-pages || true
}

# GH_PAT cannot add, edit, or delete Actions YAML. Warden's live tip already has
# .github/workflows/publish-mcp-registry.yml (the MCP registry publish workflow).
# The satellite map excludes it from rsync so the monorepo copy is not a workflow
# edit; the clone wipe would otherwise stage a deletion. Put the exact blob from
# the current GitHub commit back into the outgoing tree.
_preserve_warden_mcp_registry_workflow() {
  local clone="$1"
  local rel=".github/workflows/publish-mcp-registry.yml"
  if ! git -C "$clone" cat-file -e "HEAD:${rel}" 2>/dev/null; then
    echo "  ⛔ warden: live tip has no ${rel} — refusing to publish a tree that would drop it" >&2
    return 1
  fi
  mkdir -p "$clone/.github/workflows"
  git -C "$clone" cat-file blob "HEAD:${rel}" > "$clone/${rel}"
  local want got
  want="$(git -C "$clone" rev-parse "HEAD:${rel}")"
  got="$(git -C "$clone" hash-object -- "$rel")"
  if [[ "$want" != "$got" ]]; then
    echo "  ⛔ warden: restored ${rel} does not match the live GitHub blob — refusing" >&2
    return 1
  fi
  echo "  ✓ preserved ${rel} from the live satellite tip"
}

_post_rsync_satellite_hook() {
  # Satellite-specific fixes after rsync, before commit (e.g. GitHub Pages root).
  local sat_id="$1"
  local clone="$2"
  local repo="$3"

  case "$sat_id" in
    warden)
      _preserve_warden_mcp_registry_workflow "$clone" || return 1
      ;;
    attested-memory)
      _mirror_attested_memory_apps "$clone"
      ;;
    dioscuri)
      _purge_dioscuri_mirror_clone "$clone"
      _mirror_landing_pages_root "$clone"
      ;;
    theoros)
      _mirror_landing_pages_root "$clone"
      ;;
    helios)
      _mirror_landing_pages_root "$clone"
      ;;
    ai-service-mesh)
      _mirror_landing_pages_root "$clone"
      ;;
    metis)
      if [[ -f "$clone/docs/landing/index.html" ]]; then
        : > "$clone/docs/landing/.nojekyll"
        echo "  ✓ docs/landing/ → GitHub Pages (workflow uploads folder)"
      fi
      ;;
    skopos)
      # Economy PQC tests + hybrid signing need oracle-core with require_pq /
      # load_pq_keypair. PyPI aimarket-oracle-core lags the monorepo; CI installs
      # vendor/oracle-core when present (see skopos/.github/workflows/ci.yml).
      # Remediation conductor imports momus.engine.remediation.escalation_for;
      # PyPI aimarket-momus==0.2.1 lacks _CODE_CORE (code:skopos → human-governance).
      # Until 0.2.2 is on PyPI, vendor the monorepo momus tree the same way Treasury does.
      mkdir -p "$clone/vendor"
      if [[ -d "$ROOT/oracles/core" ]]; then
        _satellite_rsync -a --delete \
          --exclude '.venv' --exclude '__pycache__' --exclude '.pytest_cache' \
          --exclude '*.egg-info' --exclude '.mypy_cache' \
          "$ROOT/oracles/core/" "$clone/vendor/oracle-core/" || return 1
        echo "  ✓ vendored oracles/core → vendor/oracle-core (CI + GHCR)"
      else
        echo "  ⚠️  oracles/core missing — PQC CI will fall back to stale PyPI"
      fi
      if [[ -d "$ROOT/momus" ]]; then
        _satellite_rsync -a --delete \
          --exclude '.venv' --exclude '__pycache__' --exclude '.pytest_cache' \
          --exclude '*.egg-info' --exclude 'data' --exclude 'frontend/node_modules' \
          --exclude 'frontend/dist' --exclude '.github' \
          "$ROOT/momus/" "$clone/vendor/momus/" || return 1
        echo "  ✓ vendored momus → vendor/momus (CI remediation / _CODE_CORE)"
      else
        echo "  ⚠️  momus/ missing — remediation CI will fall back to PyPI aimarket-momus"
      fi
      if [[ -f "$clone/docs/landing/index.html" ]]; then
        : > "$clone/docs/landing/.nojekyll"
        echo "  ✓ docs/landing/ → GitHub Pages (workflow uploads folder)"
      fi
      ;;
    basanos)
      if [[ -f "$clone/docs/landing/index.html" ]]; then
        : > "$clone/docs/landing/.nojekyll"
        echo "  ✓ docs/landing/ → GitHub Pages (workflow uploads folder)"
      fi
      ;;
    dolos)
      if [[ -f "$clone/docs/landing/index.html" ]]; then
        : > "$clone/docs/landing/.nojekyll"
        echo "  ✓ docs/landing/ → GitHub Pages (workflow uploads folder)"
      fi
      ;;
    hestia)
      if [[ -f "$clone/docs/landing/index.html" ]]; then
        : > "$clone/docs/landing/.nojekyll"
        echo "  ✓ docs/landing/ → GitHub Pages (workflow uploads folder)"
      fi
      ;;
    histor)
      if [[ -f "$clone/docs/landing/index.html" ]]; then
        : > "$clone/docs/landing/.nojekyll"
        echo "  ✓ docs/landing/ → GitHub Pages (workflow uploads folder + CI badge JSON)"
      fi
      ;;
    alien-monitor)
      # AI registry loader reads scripts/satellite-map.yaml on the satellite — the published
      # copy (github_published: false entries dropped), never the raw central map.
      mkdir -p "$clone/scripts"
      if [[ -f "$ROOT/scripts/satellite-map.yaml" ]]; then
        python3 "$ROOT/scripts/write_published_satellite_map.py" "$clone/scripts/satellite-map.yaml"
        echo "  ✓ scripts/satellite-map.yaml (published entries only) → satellite scripts/"
      fi
      ;;
    gaia)
      # Satellite Docker build needs oracle-core without the monorepo path.
      mkdir -p "$clone/vendor"
      if [[ -d "$ROOT/oracles/core" ]]; then
        _satellite_rsync -a --delete \
          --exclude '.venv' --exclude '__pycache__' --exclude '.pytest_cache' \
          --exclude '*.egg-info' --exclude '.mypy_cache' \
          "$ROOT/oracles/core/" "$clone/vendor/oracle-core/" || return 1
        echo "  ✓ vendored oracles/core → vendor/oracle-core (GHCR standalone)"
      else
        echo "  ⚠️  oracles/core missing — Dockerfile.standalone will fail until vendored"
      fi
      if [[ -f "$clone/docs/landing/index.html" ]]; then
        : > "$clone/docs/landing/.nojekyll"
        echo "  ✓ docs/landing/ → GitHub Pages (workflow uploads folder)"
      fi
      ;;
    symmartys)
      # SYMMARTYS's CI, release and Dockerfile.standalone install oracle-core from vendor/.
      mkdir -p "$clone/vendor"
      if [[ -d "$ROOT/oracles/core" ]]; then
        _satellite_rsync -a --delete \
          --exclude '.venv' --exclude '__pycache__' --exclude '.pytest_cache' \
          --exclude '*.egg-info' --exclude '.mypy_cache' \
          "$ROOT/oracles/core/" "$clone/vendor/oracle-core/" || return 1
        echo "  ✓ vendored oracles/core → vendor/oracle-core (CI + GHCR standalone)"
      else
        echo "  ⚠️  oracles/core missing — CI and Dockerfile.standalone will fail until vendored"
      fi
      if [[ -f "$clone/docs/landing/index.html" ]]; then
        : > "$clone/docs/landing/.nojekyll"
        echo "  ✓ docs/landing/ → GitHub Pages (workflow uploads folder)"
      fi
      ;;
    momus)
      # MOMUS's standalone Docker build needs oracle-core without the monorepo path.
      mkdir -p "$clone/vendor"
      if [[ -d "$ROOT/oracles/core" ]]; then
        _satellite_rsync -a --delete \
          --exclude '.venv' --exclude '__pycache__' --exclude '.pytest_cache' \
          --exclude '*.egg-info' --exclude '.mypy_cache' \
          "$ROOT/oracles/core/" "$clone/vendor/oracle-core/" || return 1
        echo "  ✓ vendored oracles/core → vendor/oracle-core (GHCR standalone)"
      else
        echo "  ⚠️  oracles/core missing — standalone Docker build will fail until vendored"
      fi
      # Protocol conformance reference for cross_check + CI parity tests (sibling
      # aimarket-protocol is absent on the GitHub satellite; monorepo Dockerfile
      # COPYs it from the tree — standalone must ship the same script).
      if [[ -d "$ROOT/aimarket-protocol/conformance" ]]; then
        _satellite_rsync -a --delete \
          --exclude '__pycache__' --exclude '.pytest_cache' \
          "$ROOT/aimarket-protocol/conformance/" "$clone/vendor/protocol-conformance/" || return 1
        echo "  ✓ vendored aimarket-protocol/conformance → vendor/protocol-conformance"
      else
        echo "  ⚠️  aimarket-protocol/conformance missing — cross-check CI will fail until vendored"
      fi
      if [[ -f "$clone/docs/landing/index.html" ]]; then
        : > "$clone/docs/landing/.nojekyll"
        echo "  ✓ docs/landing/ → GitHub Pages (workflow uploads folder)"
      fi
      ;;
    treasury)
      # The Treasury depends on BOTH oracle-core AND aimarket-momus; vendor both for standalone.
      mkdir -p "$clone/vendor"
      if [[ -d "$ROOT/oracles/core" ]]; then
        _satellite_rsync -a --delete \
          --exclude '.venv' --exclude '__pycache__' --exclude '.pytest_cache' \
          --exclude '*.egg-info' --exclude '.mypy_cache' \
          "$ROOT/oracles/core/" "$clone/vendor/oracle-core/" || return 1
        echo "  ✓ vendored oracles/core → vendor/oracle-core"
      fi
      if [[ -d "$ROOT/momus" ]]; then
        _satellite_rsync -a --delete \
          --exclude '.venv' --exclude '__pycache__' --exclude '.pytest_cache' \
          --exclude '*.egg-info' --exclude 'data' --exclude 'frontend/node_modules' \
          --exclude 'frontend/dist' --exclude '.github' \
          "$ROOT/momus/" "$clone/vendor/momus/" || return 1
        echo "  ✓ vendored momus → vendor/momus (Treasury imports aimarket-momus)"
      else
        echo "  ⚠️  momus/ missing — Treasury standalone build will fail until vendored"
      fi
      if [[ -f "$clone/docs/landing/index.html" ]]; then
        : > "$clone/docs/landing/.nojekyll"
        echo "  ✓ docs/landing/ → GitHub Pages (workflow uploads folder)"
      fi
      ;;
    atlas)
      if [[ -f "$clone/docs/landing/index.html" ]]; then
        : > "$clone/docs/landing/.nojekyll"
        echo "  ✓ docs/landing/ → GitHub Pages (workflow uploads folder)"
      fi
      ;;
    logos)
      # LOGOS's standalone Docker build needs oracle-core without the monorepo path.
      mkdir -p "$clone/vendor"
      if [[ -d "$ROOT/oracles/core" ]]; then
        _satellite_rsync -a --delete \
          --exclude '.venv' --exclude '__pycache__' --exclude '.pytest_cache' \
          --exclude '*.egg-info' --exclude '.mypy_cache' \
          "$ROOT/oracles/core/" "$clone/vendor/oracle-core/" || return 1
        echo "  ✓ vendored oracles/core → vendor/oracle-core (GHCR standalone)"
      else
        echo "  ⚠️  oracles/core missing — standalone Docker build will fail until vendored"
      fi
      if [[ -f "$clone/docs/landing/index.html" ]]; then
        : > "$clone/docs/landing/.nojekyll"
        echo "  ✓ docs/landing/ → GitHub Pages (workflow uploads folder)"
      fi
      ;;
    signal-hunt)
      if [[ -f "$clone/docs/landing/index.html" ]]; then
        : > "$clone/docs/landing/.nojekyll"
        echo "  ✓ docs/landing/ → GitHub Pages (workflow uploads folder)"
      fi
      ;;
    use-cases-portal)
      # Static portal root is the Pages artifact (see .github/workflows/pages.yml).
      : > "$clone/.nojekyll"
      echo "  ✓ use-cases-portal root → GitHub Pages"
      ;;
    aimarket-mcp)
      echo "  Glama:   https://glama.ai/mcp/servers/${GITHUB_ORG}/aimarket-mcp"
      echo "  MCP Registry: io.github.alexar76/aimarket-mcp"
      ;;
  esac
}

_mirror_landing_pages_root() {
  local clone="$1"
  if [[ -f "$clone/landing/index.html" ]]; then
    cp "$clone/landing/index.html" "$clone/index.html"
    if [[ -f "$clone/landing/.nojekyll" ]]; then
      cp "$clone/landing/.nojekyll" "$clone/.nojekyll"
    else
      : > "$clone/.nojekyll"
    fi
    echo "  ✓ landing/index.html → index.html (GitHub Pages branch / root)"
  fi
}

_purge_dioscuri_mirror_clone() {
  local clone="$1"
  local stray
  for stray in main.py config.yaml pipeline_worker.py finance_schemas.py finance_stats.py marketplace_taxonomy.py product_pnl.py; do
    rm -f "$clone/$stray"
  done
  for stray in acex web agents ai-service-mesh aimarket-hub alien-monitor argus lottery oracles platon plugins ecosystem-landing dioscuri contracts deploy config core; do
    rm -rf "$clone/$stray"
  done
  rm -f "$clone/scripts/mirror_satellites.sh" "$clone/scripts/publish_all_repos.sh" "$clone/scripts/satellite-map.yaml"
}

export_dioscuri() {
  local sat_id="dioscuri"
  local extra_excludes
  extra_excludes="$(_python_map exclude-paths dioscuri)"
  export_simple "$sat_id" "dioscuri" "dioscuri" "mit" "$extra_excludes"
}

export_helios() {
  local sat_id="helios"
  local extra_excludes
  extra_excludes="$(_python_map exclude-paths helios)"
  export_simple "$sat_id" "helios" "helios" "mit" "$extra_excludes"
}

export_course() {
  # Build GitHub Pages + Colab assets, then rsync a courses/<name>/ folder to its satellite repo.
  local sat_id="$1"
  local src_rel="$2"
  local repo="$3"

  if [[ ! -d "$ROOT/$src_rel" ]]; then
    echo "  ⚠️  SKIP: $src_rel missing (full monorepo required)"
    return 1
  fi
  echo "  Building course site + Colab notebooks …"
  python3 "$ROOT/$src_rel/scripts/build_course_assets.py"
  export_simple "$sat_id" "$src_rel" "$repo" "mit"
}

# ── Publication notice on every satellite README ───────────────────────────
# See docs/repository-canonical-policy.md — the monorepo is canonical for
# every satellite. A `live` satellite (the default) takes pull requests and
# imports merged ones back; a `mirror` satellite is read-only (a push there is
# overwritten on the next sync). The banner tells visitors which door is open.
# Idempotent — re-running does not re-inject.
#
# Placement (2026-10-29): one line, BELOW the badge block when the README has
# one, else below the H1. Until then it was five quoted lines above the title,
# so on 51 of 53 satellites the first screen a visitor saw was the banner, not
# what the project is or how to install it (growth review 2026-10-29).
_inject_mirror_banner() {
  local target="$1"
  local sat_id="$2"
  local repo="$3"
  local readme="$target/README.md"
  local banner_marker="<!-- aicom-mirror-notice -->"

  [[ -f "$readme" ]] || return 0
  if grep -qF "$banner_marker" "$readme" 2>/dev/null; then
    return 0
  fi

  local mode
  mode="$(_satellite_history_mode "$sat_id")"

  local banner
  if [[ "$mode" == "live" ]]; then
    banner="$(printf '> 🔄 Synced from the [AI-Factory monorepo](https://github.com/%s/aicom) (append-only history). **Pull requests are welcome** — merged PRs are imported back and re-synced here. [Issues](https://github.com/%s/%s/issues) · [Pull requests](https://github.com/%s/%s/pulls)' "$GITHUB_ORG" "$GITHUB_ORG" "$repo" "$GITHUB_ORG" "$repo")"
  else
    banner="$(printf '> 📖 Read-only mirror of the [AI-Factory monorepo](https://github.com/%s/aicom): a commit pushed here is overwritten on the next sync. Found a bug or have a request? [Open an issue](https://github.com/%s/%s/issues).' "$GITHUB_ORG" "$GITHUB_ORG" "$repo")"
  fi

  # Anchor: the end of the badge block, else the first H1, else the top.
  local anchor_line=""
  anchor_line="$(grep -nF -m1 '<!-- /aicom-readme-badges -->' "$readme" | cut -d: -f1 || true)"
  if [[ -z "$anchor_line" ]]; then
    anchor_line="$(grep -nE -m1 '^# ' "$readme" | cut -d: -f1 || true)"
  fi

  local tmp
  tmp="$(mktemp)"
  if [[ -n "$anchor_line" ]]; then
    {
      head -n "$anchor_line" "$readme"
      printf '\n%s\n%s\n' "$banner_marker" "$banner"
      tail -n +"$((anchor_line + 1))" "$readme"
    } > "$tmp"
  else
    {
      printf '%s\n%s\n\n' "$banner_marker" "$banner"
      cat "$readme"
    } > "$tmp"
  fi
  mv "$tmp" "$readme"
  echo "  ✓ $([ "$mode" = live ] && echo LIVE || echo MIRROR) banner injected into README.md (below $([ -n "$anchor_line" ] && echo "line $anchor_line" || echo top))"
}

# README + CI expect docs/badges/coverage.svg and scripts/ at satellite repo root.
_copy_badge_tooling() {
  local clone="$1"
  local svg_src="${2:-}"
  local script_src="${3:-$ROOT/scripts}"

  if [[ -f "$script_src/ci_static_badge.sh" && -f "$script_src/generate_static_badge.py" ]]; then
    mkdir -p "$clone/scripts"
    cp "$script_src/ci_static_badge.sh" "$script_src/generate_static_badge.py" "$clone/scripts/"
    chmod +x "$clone/scripts/ci_static_badge.sh"
    if [[ -f "$script_src/ci_coverage_badge.sh" && -f "$script_src/generate_coverage_badge.py" ]]; then
      cp "$script_src/ci_coverage_badge.sh" "$script_src/generate_coverage_badge.py" "$clone/scripts/"
      chmod +x "$clone/scripts/ci_coverage_badge.sh"
      # ci_coverage_badge.sh also runs generate_tests_badge.py; without it every synced
      # satellite's CI failed, and on 2026-10-20 it was added to aimarket-mcp by hand on GitHub.
      if [[ -f "$script_src/generate_tests_badge.py" ]]; then
        cp "$script_src/generate_tests_badge.py" "$clone/scripts/"
      fi
    fi
    echo "  ✓ scripts/ (coverage badge CI at repo root)"
  fi
  if [[ -n "$svg_src" && -f "$svg_src" ]]; then
    mkdir -p "$clone/docs/badges"
    local badge_dir
    badge_dir="$(dirname "$svg_src")"
    # Copy all self-hosted badge SVGs (ci/license/extras), not only coverage.
    shopt -s nullglob
    local svg
    for svg in "$badge_dir"/*.svg; do
      cp "$svg" "$clone/docs/badges/"
    done
    shopt -u nullglob
    # Ensure coverage.svg exists even if source used a different name path.
    [[ -f "$clone/docs/badges/coverage.svg" ]] || cp "$svg_src" "$clone/docs/badges/coverage.svg"
    echo "  ✓ docs/badges/*.svg (repo root)"
  fi
}

# CI + coverage badges (scripts/inject_readme_badges.py) — idempotent on mirror clone.
_inject_readme_badges() {
  local sat_id="$1"
  local target="$2"
  local readme="$target/README.md"
  [[ -f "$readme" ]] || return 0
  if python3 "$ROOT/scripts/inject_readme_badges.py" --satellite "$sat_id" --readme "$readme" 2>/dev/null; then
    echo "  ✓ README badges (CI + coverage)"
  fi
}

export_desktop_monorepo() {
  local sat_id="aimarket-desktop"
  local repo="aimarket-desktop"
  local remote_url
  remote_url="$(satellite_remote_url "$repo")"

  echo ""
  echo "━━━ ${sat_id} ━━━"
  echo "  Layout:  desktop-integrations/{app} → apps/{app}"
  echo "           desktop-integrations/packages → packages/"
  echo "  Remote:  ${GITHUB_HOST}/${GITHUB_ORG}/${repo}"

  if [[ ! -d "$ROOT/desktop-integrations" ]]; then
    echo "  ⚠️  SKIP: desktop-integrations missing (full monorepo required)"
    return 1
  fi

  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "  [dry-run] would build desktop monorepo layout → $repo/"
    return 0
  fi

  local clone="$WORKDIR/${repo}"

  if git_auth ls-remote "$remote_url" "refs/heads/$BRANCH" &>/dev/null; then
    git_auth clone --depth 1 --branch "$BRANCH" "$remote_url" "$clone" 2>/dev/null || {
      git_auth clone --depth 1 "$remote_url" "$clone"
      (cd "$clone" && git checkout -B "$BRANCH" 2>/dev/null || git checkout -b "$BRANCH")
    }
  else
    mkdir -p "$clone"
    (cd "$clone" && git init && git checkout -b "$BRANCH")
    echo "  ℹ️  Remote repo not found — initializing fresh"
  fi

  # Clean existing files (preserve .git)
  find "$clone" -mindepth 1 -not -name '.git' -not -path '*/.git/*' -exec rm -rf {} + 2>/dev/null || true

  # Build apps/ from desktop-integrations SKUs
  mkdir -p "$clone/apps"
  local skus
  skus=$(_python_map desktop-skus 2>/dev/null || echo "")
  if [[ -z "$skus" ]]; then
    # Fallback: list dirs
    for d in "$ROOT"/desktop-integrations/*/; do
      local name
      name=$(basename "$d")
      [[ "$name" == "packages" ]] && continue
      [[ "$name" == .* ]] && continue
      skus="$skus $name"
    done
  fi

  local rsync_base_args=(-a --exclude .git --exclude .claude --exclude .cursor --exclude .venv --exclude venv --exclude node_modules --exclude __pycache__ --exclude .pytest_cache --exclude .dart_tool --exclude build --exclude .build --exclude dist --exclude .DS_Store \
    --include '.env.example' --include 'quality-public-key.pem' --exclude .env --exclude '.env.*' --exclude '*.key' --exclude '*.pem' --exclude '*.enc' --exclude data/secrets --exclude '*_signing_key' --exclude '*_vrf_sk' --exclude dataset_salt)

  for sku in $skus; do
    # Allowlist sku names — prevents path traversal via rogue manifest entries (SH-1).
    if [[ ! "$sku" =~ ^[a-z0-9-]+$ ]]; then
      echo "  ⚠️  Skipping invalid sku name: $sku"
      continue
    fi
    local src_dir="$ROOT/desktop-integrations/$sku"
    local dst_dir="$clone/apps/$sku"
    if [[ -d "$src_dir" ]]; then
      mkdir -p "$dst_dir"
      _satellite_rsync "${rsync_base_args[@]}" "$src_dir/" "$dst_dir/" || return 1
      echo "  ✓ apps/$sku"

      # ── Language packs (colocated) ──
      local lp_src="$ROOT/desktop-integrations/$sku/language-packs"
      local lp_dst="$dst_dir/language-packs"
      if [[ -d "$lp_src" ]]; then
        mkdir -p "$lp_dst"
        _satellite_rsync "${rsync_base_args[@]}" "$lp_src/" "$lp_dst/" || return 1
        echo "    ↳ language-packs from desktop-integrations/$sku/"
      fi
    else
      echo "  ⚠️  SKU directory missing: desktop-integrations/$sku"
    fi
  done

  # Packages
  local pkgs_src="$ROOT/desktop-integrations/packages"
  if [[ -d "$pkgs_src" ]]; then
    mkdir -p "$clone/packages"
    _satellite_rsync "${rsync_base_args[@]}" "$pkgs_src/" "$clone/packages/" || return 1
    echo "  ✓ packages/ (aicom_desktop_core, aicom_platform_init)"
  fi

  # ── Generate melos.yaml ──
  _generate_melos_yaml "$clone" "$skus"

  # Root README from monorepo (product gallery + ecosystem)
  if [[ -f "$ROOT/desktop-integrations/README.md" ]]; then
    cp "$ROOT/desktop-integrations/README.md" "$clone/README.md"
    echo "  ✓ README.md (from desktop-integrations/)"
  fi

  # ── Governance files ──
  _copy_governance "$clone" "mit" "aimarket-desktop" "desktop-monorepo"
  _copy_github_templates "$clone"

  # ── CI workflow ──
  mkdir -p "$clone/.github/workflows"
  _generate_desktop_ci "$clone"

  _copy_badge_tooling "$clone" "$ROOT/desktop-integrations/docs/badges/coverage.svg"

  _inject_mirror_banner "$clone" "$sat_id" "$repo"
  _inject_readme_badges "$sat_id" "$clone"

  _commit_and_push "$clone" "$sat_id" "$remote_url" "$repo" "mit"
}

_courses_skus() {
  local skus=""
  for d in "$ROOT/courses"/*-course/; do
    [[ -d "$d" ]] || continue
    skus="$skus $(basename "$d")"
  done
  echo "$skus"
}

export_courses_monorepo() {
  local sat_id="aimarket-courses"
  local repo="aimarket-courses"
  local remote_url
  remote_url="$(satellite_remote_url "$repo")"

  echo ""
  echo "━━━ ${sat_id} ━━━"
  echo "  Layout:  courses/*-course/ → {course}/ (monorepo root, like desktop apps/)"
  echo "  Remote:  ${GITHUB_HOST}/${GITHUB_ORG}/${repo}"

  if [[ ! -d "$ROOT/courses" ]]; then
    echo "  ⚠️  SKIP: courses/ missing (full monorepo required)"
    return 1
  fi

  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "  [dry-run] would build course monorepo → $repo/"
    return 0
  fi

  local desc=""
  desc="$(python3 - <<PY
import yaml
from pathlib import Path
m = yaml.safe_load(Path("${ROOT}/scripts/satellite-map.yaml").read_text(encoding="utf-8"))
for s in m.get("satellites") or []:
    if s.get("id") == "${sat_id}":
        print(s.get("description") or "")
        break
PY
)"
  _ensure_satellite_repo "$GITHUB_ORG" "$repo" "$desc" || return 1
  if _satellite_admin_allowed; then
    python3 "$ROOT/scripts/ensure_github_pages.py" "$GITHUB_ORG" "$repo" || true
  fi

  local clone="$WORKDIR/${repo}"

  if git_auth ls-remote "$remote_url" "refs/heads/$BRANCH" &>/dev/null; then
    git_auth clone --depth 1 --branch "$BRANCH" "$remote_url" "$clone" 2>/dev/null || {
      git_auth clone --depth 1 "$remote_url" "$clone"
      (cd "$clone" && git checkout -B "$BRANCH" 2>/dev/null || git checkout -b "$BRANCH")
    }
  else
    mkdir -p "$clone"
    (cd "$clone" && git init && git checkout -b "$BRANCH")
    echo "  ℹ️  Remote repo not found — initializing fresh"
  fi

  find "$clone" -mindepth 1 -not -name '.git' -not -path '*/.git/*' -exec rm -rf {} + 2>/dev/null || true

  local rsync_base=(-a --exclude .git --exclude .claude --exclude .cursor --exclude .venv --exclude venv
    --exclude node_modules --exclude __pycache__ --exclude .pytest_cache --exclude .mypy_cache
    --exclude build --exclude .build --exclude dist --exclude .DS_Store --exclude site --exclude .github
    --exclude .coverage --exclude coverage.json
    --include '.env.example' --include 'quality-public-key.pem' --exclude .env --exclude '.env.*' --exclude '*.key' --exclude '*.pem' --exclude '*.enc'
    --exclude data/secrets --exclude '*_signing_key' --exclude '*_vrf_sk' --exclude dataset_salt)

  for sku in $(_courses_skus); do
    echo "  Building $sku (notebooks + site) …"
    python3 "$ROOT/courses/$sku/scripts/build_course_assets.py"
  done

  python3 "$ROOT/courses/_tooling/sync_course_readmes.py"
  python3 "$ROOT/courses/_tooling/sync_site_assets.py"
  python3 "$ROOT/courses/_tooling/update_monorepo_coverage.py" || true
  python3 "$ROOT/courses/_tooling/verify_course_readmes.py" || return 1
  echo "  ✓ README badges, site assets, coverage badge"

  cp "$ROOT/courses/README.md" "$clone/README.md"
  cp "$ROOT/courses/catalog.yaml" "$clone/catalog.yaml"
  cp "$ROOT/courses/.gitignore" "$clone/.gitignore" 2>/dev/null || true
  _satellite_rsync "${rsync_base[@]}" "$ROOT/courses/_shared/" "$clone/_shared/" || return 1
  _satellite_rsync "${rsync_base[@]}" "$ROOT/courses/_tooling/" "$clone/_tooling/" || return 1
  echo "  ✓ README.md, catalog.yaml, _shared/, _tooling/"

  for sku in $(_courses_skus); do
    mkdir -p "$clone/$sku"
    _satellite_rsync "${rsync_base[@]}" "$ROOT/courses/$sku/" "$clone/$sku/" || return 1
    echo "  ✓ $sku/"
  done

  python3 "$clone/_tooling/build_monorepo_pages.py"
  echo "  ✓ site/ (portal + per-course Pages)"

  _copy_governance "$clone" "mit" "$repo" "courses-monorepo"
  _copy_github_templates "$clone"
  mkdir -p "$clone/.github/workflows"
  _generate_courses_ci "$clone"

  _copy_badge_tooling "$clone" "$ROOT/courses/docs/badges/coverage.svg"

  _inject_mirror_banner "$clone" "$sat_id" "$repo"
  _inject_readme_badges "$sat_id" "$clone"

  _commit_and_push "$clone" "$sat_id" "$remote_url" "$repo" "mit"
}

_generate_courses_ci() {
  local target="$1"
  cat > "$target/.github/workflows/ci.yml" <<'CIEOF'
name: CI

on:
  push:
    branches: ["main"]
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  pytest-courses:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        course:
          - orchestration-course
          - verifiable-randomness-course
          - mcp-security-course
          - agent-economy-course
          - mathematics-of-trust-course
          - optimization-with-proofs-course
          - smart-contracts-course
          - ai-factory-course
          - 3d-data-viz-course
          - physics-inspired-computing-course
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683  # v4.2.2

      - uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065  # v5.6.0
        with:
          python-version: "3.12"

      - name: Install & test course
        working-directory: ${{ matrix.course }}
        run: |
          python -m pip install --upgrade pip
          if [[ "${{ matrix.course }}" == orchestration-course || "${{ matrix.course }}" == agent-economy-course ]]; then
            mkdir -p _deps
            git clone --depth 1 https://github.com/alexar76/acex.git _deps/acex
            git clone --depth 1 https://github.com/alexar76/aimarket-hub.git _deps/aimarket-hub
            git clone --depth 1 https://github.com/alexar76/aimarket-agent.git _deps/aimarket-agent
            python3 scripts/patch_aimarket_hub.py _deps/aimarket-hub 2>/dev/null || true
            pip install -e _deps/aimarket-agent -e _deps/aimarket-hub
          fi
          ORACLES=$(python3 -c "import json; print(len(json.load(open('course.config.json')).get('oracles') or []))")
          if [[ "$ORACLES" != "0" ]]; then
            git clone --depth 1 https://github.com/alexar76/oracles.git _deps/oracles
            python3 <<'PY'
          import json, subprocess, sys
          cfg = json.load(open("course.config.json"))
          for pkg in cfg.get("oracles") or []:
              subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "-e", f"_deps/oracles/{pkg}"])
          PY
          fi
          EXTRAS=$(python3 -c "import json; print(json.load(open('course.config.json')).get('pip_extras_default','[dev]'))")
          pip install -e ".${EXTRAS}"
          pytest -q --maxfail=3
          python3 scripts/build_course_assets.py

  portal-build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683  # v4.2.2
      - uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065  # v5.6.0
        with:
          python-version: "3.12"
      - name: Build unified Pages tree
        run: python3 _tooling/build_monorepo_pages.py
CIEOF
  cat > "$target/.github/workflows/pages.yml" <<'PAGESEOF'
name: Deploy Pages

on:
  push:
    branches: ["main"]
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: pages
  cancel-in-progress: true

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683  # v4.2.2
      - uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065  # v5.6.0
        with:
          python-version: "3.12"
      - name: Build portal + all course sites
        run: |
          for d in *-course; do python3 "$d/scripts/build_course_assets.py"; done
          python3 _tooling/build_monorepo_pages.py
      - uses: actions/upload-pages-artifact@56afc609e74202658d3ffba0e8f6dda462b719fa  # v3.0.1
        with:
          path: site
  deploy:
    needs: build
    permissions:
      pages: write
      id-token: write
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - id: deployment
        uses: actions/deploy-pages@d6db90164ac5ed86f2b6aed7e0febac5b3c0c03e  # v4.0.5
PAGESEOF
  echo "  ✓ .github/workflows/ci.yml + pages.yml (course matrix)"
}

export_plugins() {
  local sat_id="aimarket-plugins"
  local repo="aimarket-plugins"
  local remote_url
  remote_url="$(satellite_remote_url "$repo")"

  echo ""
  echo "━━━ ${sat_id} ━━━"
  echo "  Source:  plugins/ → plugins/"
  echo "           aimarket-hub/plugins/aimarket-provenance → plugins/aimarket-provenance"
  echo "  Remote:  ${GITHUB_HOST}/${GITHUB_ORG}/${repo}"

  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "  [dry-run] would build plugins layout → $repo/"
    return 0
  fi

  local clone="$WORKDIR/${repo}"

  if git_auth ls-remote "$remote_url" "refs/heads/$BRANCH" &>/dev/null; then
    git_auth clone --depth 1 --branch "$BRANCH" "$remote_url" "$clone" 2>/dev/null || {
      git_auth clone --depth 1 "$remote_url" "$clone"
      (cd "$clone" && git checkout -B "$BRANCH" 2>/dev/null || git checkout -b "$BRANCH")
    }
  else
    mkdir -p "$clone"
    (cd "$clone" && git init && git checkout -b "$BRANCH")
  fi

  find "$clone" -mindepth 1 -not -name '.git' -not -path '*/.git/*' -exec rm -rf {} + 2>/dev/null || true

  # BEGIN plugin export filters: also exercised against disposable local trees.
  local rsync_args=(-a --include '.env.example' --include 'quality-public-key.pem')
  local -a base_excludes=()
  while IFS= read -r pat; do
    [[ -n "$pat" ]] && base_excludes+=("$pat")
  done < <(python3 "$ROOT/scripts/aicom_publish_config.py" list-rsync-excludes)
  if (( ${#base_excludes[@]} < 20 )); then
    echo "refusing plugin export: canonical secret exclusions are unavailable" >&2
    return 1
  fi
  for pat in "${base_excludes[@]}"; do
    rsync_args+=(--exclude "$pat")
  done
  # Importing a provider for capability-sync can create relative data/ identities.
  # Plugin packages have no tracked data/ assets: runtime state is never source.
  rsync_args+=(--exclude data)
  # END plugin export filters

  # Main plugins
  mkdir -p "$clone/plugins"
  if [[ -d "$ROOT/plugins" ]]; then
    _satellite_rsync "${rsync_args[@]}" --exclude .github "$ROOT/plugins/" "$clone/plugins/" || return 1
    echo "  ✓ plugins/"
  fi

  # Extra: aimarket-provenance from aimarket-hub
  local provenance_src="$ROOT/aimarket-hub/plugins/aimarket-provenance"
  if [[ -d "$provenance_src" ]]; then
    mkdir -p "$clone/plugins/aimarket-provenance"
    _satellite_rsync "${rsync_args[@]}" "$provenance_src/" "$clone/plugins/aimarket-provenance/" || return 1
    echo "  ✓ plugins/aimarket-provenance (from aimarket-hub)"
  fi

  # Glama / Docker: root Dockerfile + glama.json (MCP stdio server for registry checks)
  local mcp_packager="$ROOT/plugins/aimarket-mcp-packager"
  if [[ -f "$mcp_packager/Dockerfile.root-context" ]]; then
    cp "$mcp_packager/Dockerfile.root-context" "$clone/Dockerfile"
    echo "  ✓ Dockerfile (from aimarket-mcp-packager/Dockerfile.root-context)"
  fi
  if [[ -f "$mcp_packager/glama.json" ]]; then
    cp "$mcp_packager/glama.json" "$clone/glama.json"
    echo "  ✓ glama.json"
  fi
  if [[ -f "$mcp_packager/server.json" ]]; then
    cp "$mcp_packager/server.json" "$clone/server.json"
    echo "  ✓ server.json (Official MCP Registry)"
  fi

  _copy_governance "$clone" "mit" "aimarket-plugins"
  _copy_github_templates "$clone"

  # Repo-root README = the 15-plugin catalog with root-relative links, generated
  # from the single source of truth (plugins/README.md). It stays MCP-forward (a
  # dedicated MCP-server section), so the Glama registry — which indexes the
  # repo-root README alongside glama.json + Dockerfile — still surfaces the
  # aimarket-mcp-packager MCP server. The packager's own full README lives at
  # plugins/aimarket-mcp-packager/README.md and is no longer hoisted to the root.
  if [[ -f "$ROOT/plugins/README.md" ]]; then
    python3 "$ROOT/scripts/build_plugins_root_readme.py" \
      "$ROOT/plugins/README.md" "$clone/README.md"
    echo "  ✓ README.md (15-plugin catalog, MCP-forward, root-relative links)"
  fi
  _inject_mirror_banner "$clone" "$sat_id" "$repo"

  if [[ -f "$ROOT/plugins/.github/workflows/ci.yml" ]]; then
    mkdir -p "$clone/.github/workflows"
    cp "$ROOT/plugins/.github/workflows/ci.yml" "$clone/.github/workflows/ci.yml"
    echo "  ✓ .github/workflows/ci.yml (plugin smoke tests)"
  fi
  # Freshness: release-on-change so the Glama maintenance signal stays current
  # (GitHub Release only on real plugin changes — never a PyPI publish).
  if [[ -f "$ROOT/plugins/.github/workflows/freshness.yml" ]]; then
    mkdir -p "$clone/.github/workflows"
    cp "$ROOT/plugins/.github/workflows/freshness.yml" "$clone/.github/workflows/freshness.yml"
    echo "  ✓ .github/workflows/freshness.yml (release-on-change keepalive)"
  fi
  if [[ -f "$ROOT/plugins/.github/workflows/publish-mcp-registry.yml" ]]; then
    mkdir -p "$clone/.github/workflows"
    cp "$ROOT/plugins/.github/workflows/publish-mcp-registry.yml" "$clone/.github/workflows/publish-mcp-registry.yml"
    echo "  ✓ .github/workflows/publish-mcp-registry.yml"
  fi
  if [[ -f "$ROOT/plugins/.github/workflows/sign-manifest-revision.yml" ]]; then
    mkdir -p "$clone/.github/workflows"
    cp "$ROOT/plugins/.github/workflows/sign-manifest-revision.yml" "$clone/.github/workflows/sign-manifest-revision.yml"
    echo "  ✓ .github/workflows/sign-manifest-revision.yml (OWASP SUPP-06)"
  fi
  if [[ -f "$ROOT/plugins/.github/workflows/publish-pypi.yml" ]]; then
    mkdir -p "$clone/.github/workflows"
    cp "$ROOT/plugins/.github/workflows/publish-pypi.yml" "$clone/.github/workflows/publish-pypi.yml"
    echo "  ✓ .github/workflows/publish-pypi.yml (PyPI Trusted Publishing)"
  fi

  _copy_badge_tooling "$clone" "$mcp_packager/docs/badges/coverage.svg" "$ROOT/plugins/scripts"

  _inject_readme_badges "$sat_id" "$clone"

  _commit_and_push "$clone" "$sat_id" "$remote_url" "$repo" "mit"
}

export_oracles() {
  local sat_id="oracles"
  local repo="oracles"
  local src_rel="oracles"
  local remote_url
  remote_url="$(satellite_remote_url "$repo")"

  echo ""
  echo "━━━ ${sat_id} ━━━"
  echo "  Source:  $src_rel/ (17 oracles + oracle-core monorepo)"
  echo "  Remote:  ${GITHUB_HOST}/${GITHUB_ORG}/${repo}"

  local src="$ROOT/$src_rel"
  [[ -d "$src" ]] || { echo "  ⚠️  SKIP: source missing: $src"; return 1; }

  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "  [dry-run] would rsync $src_rel/ → $repo/ (exclude .git, .gitea, .claude, .cursor)"
    return 0
  fi

  _ensure_satellite_repo "$GITHUB_ORG" "$repo" \
    "Verifiable AI-economy oracles — Platon, Chronos, Lattice, Murmuration, Lumen, Colony, and Turing on shared oracle-core." \
    || return 1

  local clone="$WORKDIR/${repo}"

  if git_auth ls-remote "$remote_url" "refs/heads/$BRANCH" &>/dev/null; then
    git_auth clone --depth 1 --branch "$BRANCH" "$remote_url" "$clone" 2>/dev/null || {
      git_auth clone --depth 1 "$remote_url" "$clone"
      (cd "$clone" && git checkout -B "$BRANCH" 2>/dev/null || git checkout -b "$BRANCH")
    }
  else
    mkdir -p "$clone"
    (cd "$clone" && git init && git checkout -b "$BRANCH")
    echo "  ℹ️  Remote repo not found — initializing fresh"
  fi

  find "$clone" -mindepth 1 -not -name '.git' -not -path '*/.git/*' -exec rm -rf {} + 2>/dev/null || true

  local rsync_args=(-a)
  rsync_args+=(--include ".env.example")
  # The release-quality verify key is public; verify_mirror_secrets.sh checks its header.
  rsync_args+=(--include "quality-public-key.pem")
  for pat in .git .gitea .claude .cursor .venv venv node_modules __pycache__ .pytest_cache .mypy_cache .dart_tool build dist .mesh_data "*.egg-info" .DS_Store .github .coverage coverage.json \
             .env ".env.*" "*.key" "*.pem" "*.enc" data/secrets "*_signing_key" "*_vrf_sk" dataset_salt; do
    rsync_args+=(--exclude "$pat")
  done

  _satellite_rsync "${rsync_args[@]}" "$src/" "$clone/" || return 1

  _copy_governance "$clone" "mit" "$repo" "oracles"
  _copy_github_templates "$clone"

  mkdir -p "$clone/.github/workflows"
  cat > "$clone/.github/workflows/ci.yml" <<'CIEOF'
name: ci
on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683  # v4.2.2

      - uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065  # v5.6.0
        with:
          python-version: "3.11"

      - name: Install oracle-core + all oracles
        run: |
          python -m pip install --upgrade pip
          # LUMEN's hub contract test imports aimarket_hub on purpose (no skip), so the hub is installed.
          git clone --no-checkout https://github.com/alexar76/aimarket-hub.git _deps/aimarket-hub
          git -C _deps/aimarket-hub checkout 0d03800fae920d1de44dee9c6e6e589b6274c631  # alexar76/aimarket-hub main, 2026-10-21
          pip install -e _deps/aimarket-hub
          pip install -e "core[dev,pqc]"
          for o in chronos lattice murmuration lumen colony turing; do
            pip install -e "oracles/$o"
          done
          pip install -e "oracles/platon/backend[dev]"

      - name: Run the whole family test suite + coverage badge
        env:
          PLATON_TESTING: "1"
          AICOM_CI_ENFORCE_BADGE_SYNC: "1"
        run: |
          bash scripts/ci_coverage_badge.sh -- \
            core/tests \
            oracles/chronos/tests \
            oracles/lattice/tests \
            oracles/murmuration/tests \
            oracles/lumen/tests \
            oracles/colony/tests \
            oracles/turing/tests \
            oracles/platon/backend/tests \
            -q --cov=core --cov=oracles
CIEOF
  echo "  ✓ .github/workflows/ci.yml (oracle family tests)"

  if [[ -f "$src/.github/workflows/publish-pypi.yml" ]]; then
    cp "$src/.github/workflows/publish-pypi.yml" "$clone/.github/workflows/publish-pypi.yml"
    echo "  ✓ .github/workflows/publish-pypi.yml (PyPI Trusted Publishing)"
  fi
  if [[ -f "$src/.github/workflows/npm-dependency-audit.yml" ]]; then
    cp "$src/.github/workflows/npm-dependency-audit.yml" "$clone/.github/workflows/npm-dependency-audit.yml"
    echo "  ✓ .github/workflows/npm-dependency-audit.yml"
  fi

  _copy_badge_tooling "$clone" "$src/docs/badges/coverage.svg"

  _inject_mirror_banner "$clone" "$sat_id" "$repo"
  _inject_readme_badges "$sat_id" "$clone"

  _commit_and_push "$clone" "$sat_id" "$remote_url" "$repo" "mit"
}

export_aicom_products() {
  # Catalog shell from monorepo aicom-products/ → alexar76/aicom-products.
  # history:live. Never wipe remote products/ (selective publish owns that tree).
  local sat_id="aicom-products"
  local repo="aicom-products"
  local src_rel="aicom-products"
  local remote_url
  remote_url="$(satellite_remote_url "$repo")"

  echo ""
  echo "━━━ ${sat_id} ━━━"
  echo "  Source:  $src_rel/ (catalog shell; preserve remote products/)"
  echo "  Remote:  ${GITHUB_HOST}/${GITHUB_ORG}/${repo}"

  local src="$ROOT/$src_rel"
  [[ -d "$src" ]] || { echo "  ⚠️  SKIP: source missing: $src"; return 1; }

  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "  [dry-run] would sync $src_rel/ → $repo/ (keep products/)"
    return 0
  fi

  _ensure_satellite_repo "$GITHUB_ORG" "$repo" \
    "Selective catalog of full AI-Factory products (prod-*) — shell from monorepo, trees published on demand." \
    || return 1

  local clone="$WORKDIR/${repo}"

  if git_auth ls-remote "$remote_url" "refs/heads/$BRANCH" &>/dev/null; then
    git_auth clone --depth 50 --branch "$BRANCH" "$remote_url" "$clone" 2>/dev/null || {
      git_auth clone --depth 50 "$remote_url" "$clone"
      (cd "$clone" && git checkout -B "$BRANCH" 2>/dev/null || git checkout -b "$BRANCH")
    }
  else
    mkdir -p "$clone"
    (cd "$clone" && git init && git checkout -b "$BRANCH")
    echo "  ℹ️  Remote repo not found — initializing fresh"
  fi

  local products_backup=""
  if [[ -d "$clone/products" ]]; then
    products_backup="$(mktemp -d "${WORKDIR}/aicom-products-products.XXXXXX")"
    _satellite_rsync -a "$clone/products/" "$products_backup/" || return 1
    echo "  ✓ preserved remote products/"
  fi

  find "$clone" -mindepth 1 -not -name '.git' -not -path '*/.git/*' -exec rm -rf {} + 2>/dev/null || true

  local rsync_args=(-a)
  rsync_args+=(--include ".env.example")
  # The release-quality verify key is public; verify_mirror_secrets.sh checks its header.
  rsync_args+=(--include "quality-public-key.pem")
  for pat in .git .claude .cursor .venv venv node_modules __pycache__ .pytest_cache .mypy_cache .DS_Store \
             .env ".env.*" "*.key" "*.pem" data/secrets; do
    rsync_args+=(--exclude "$pat")
  done
  rsync_args+=(--exclude "products/")
  _satellite_rsync "${rsync_args[@]}" "$src/" "$clone/" || return 1

  mkdir -p "$clone/products"
  if [[ -n "$products_backup" && -d "$products_backup" ]]; then
    _satellite_rsync -a "$products_backup/" "$clone/products/" || return 1
    echo "  ✓ restored products/ after shell sync"
  elif [[ -f "$src/products/.gitkeep" ]]; then
    cp "$src/products/.gitkeep" "$clone/products/.gitkeep"
  fi

  _copy_governance "$clone" "mit" "$repo" "aicom-products"
  _inject_mirror_banner "$clone" "$sat_id" "$repo"
  _inject_readme_badges "$sat_id" "$clone"
  _commit_and_push "$clone" "$sat_id" "$remote_url" "$repo" "mit"
}

export_platon() {
  local sat_id="platon"
  local repo="platon"
  local src_rel="platon"
  local remote_url
  remote_url="$(satellite_remote_url "$repo")"

  echo ""
  echo "━━━ ${sat_id} (Platon UMBRAL cave) ━━━"
  echo "  Source:  $src_rel/ — standalone educational app for oracle #1"
  echo "  Remote:  ${GITHUB_HOST}/${GITHUB_ORG}/${repo}"
  echo "  Live:    oracles.modelmarket.dev/platon/umbral"

  local src="$ROOT/$src_rel"
  [[ -d "$src" ]] || { echo "  ⚠️  SKIP: source missing: $src"; return 1; }

  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "  [dry-run] would rsync $src_rel/ → $repo/ (exclude .git, data, gitea, ecosystem)"
    return 0
  fi

  _ensure_satellite_repo "$GITHUB_ORG" "$repo" \
    "Platon UMBRAL — educational cave app for oracle #1: 32D dynamical shadow oracle with live AIMarket backend." \
    || return 1

  local clone="$WORKDIR/${repo}"

  if git_auth ls-remote "$remote_url" "refs/heads/$BRANCH" &>/dev/null; then
    git_auth clone --depth 1 --branch "$BRANCH" "$remote_url" "$clone" 2>/dev/null || {
      git_auth clone --depth 1 "$remote_url" "$clone"
      (cd "$clone" && git checkout -B "$BRANCH" 2>/dev/null || git checkout -b "$BRANCH")
    }
  else
    mkdir -p "$clone"
    (cd "$clone" && git init && git checkout -b "$BRANCH")
    echo "  ℹ️  Remote repo not found — initializing fresh"
  fi

  find "$clone" -mindepth 1 -not -name '.git' -not -path '*/.git/*' -exec rm -rf {} + 2>/dev/null || true

  local rsync_args=(-a)
  rsync_args+=(--include ".env.example")
  # The release-quality verify key is public; verify_mirror_secrets.sh checks its header.
  rsync_args+=(--include "quality-public-key.pem")
  for pat in .git .gitea .claude .cursor .venv venv node_modules __pycache__ .pytest_cache .mypy_cache .dart_tool build dist .mesh_data "*.egg-info" .DS_Store data gitea ecosystem .github .coverage coverage.json \
             .env ".env.*" "*.key" "*.pem" "*.enc" data/secrets "*_signing_key" "*_vrf_sk" dataset_salt; do
    rsync_args+=(--exclude "$pat")
  done

  _satellite_rsync "${rsync_args[@]}" "$src/" "$clone/" || return 1

  _copy_governance "$clone" "mit" "$repo" "platon"
  _copy_github_templates "$clone"

  mkdir -p "$clone/.github/workflows"
  cat > "$clone/.github/workflows/ci.yml" <<'CIEOF'
name: ci
on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683  # v4.2.2

      - uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065  # v5.6.0
        with:
          python-version: "3.11"

      - name: Backend tests + coverage badge
        env:
          PLATON_TESTING: "1"
          AICOM_CI_ENFORCE_BADGE_SYNC: "1"
        run: |
          python -m pip install --upgrade pip
          pip install -e "backend[dev]"
          bash scripts/ci_coverage_badge.sh -- backend/tests -q --cov=backend

      - uses: actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020  # v4.4.0
        with:
          node-version: "20"
          cache: npm
          cache-dependency-path: frontend/package-lock.json

      - name: Frontend build
        working-directory: frontend
        run: npm ci && npm run build
CIEOF
  echo "  ✓ .github/workflows/ci.yml (backend + frontend build)"

  # rsync excludes .github, so the OIDC publish workflow has to be copied
  # explicitly — same as plugins and oracles. Without this, alexar76/platon
  # never receives publish-pypi.yml and PyPI Trusted Publishing cannot run.
  if [[ -f "$src/.github/workflows/publish-pypi.yml" ]]; then
    cp "$src/.github/workflows/publish-pypi.yml" "$clone/.github/workflows/publish-pypi.yml"
    echo "  ✓ .github/workflows/publish-pypi.yml (PyPI Trusted Publishing)"
  fi

  local badge_svg="$src/docs/badges/coverage.svg"
  [[ -f "$badge_svg" ]] || badge_svg="$ROOT/oracles/docs/badges/coverage.svg"
  _copy_badge_tooling "$clone" "$badge_svg"

  _inject_mirror_banner "$clone" "$sat_id" "$repo"
  _inject_readme_badges "$sat_id" "$clone"

  _commit_and_push "$clone" "$sat_id" "$remote_url" "$repo" "mit"
}

export_lottery() {
  local sat_id="lottery"
  local repo="lottery"
  local src_rel="lottery"
  local remote_url
  remote_url="$(satellite_remote_url "$repo")"

  echo ""
  echo "━━━ ${sat_id} (AI-Agent Oracle Lottery) ━━━"
  echo "  Source:  $src_rel/ — on-chain lottery dApp (contracts + relayer + showcase)"
  echo "  Remote:  ${GITHUB_HOST}/${GITHUB_ORG}/${repo}"
  echo "  Live:    lottery.modelmarket.dev"

  local src="$ROOT/$src_rel"
  [[ -d "$src" ]] || { echo "  ⚠️  SKIP: source missing: $src"; return 1; }

  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "  [dry-run] would rsync $src_rel/ → $repo/ (exclude .git, .github, .env)"
    return 0
  fi

  _ensure_satellite_repo "$GITHUB_ORG" "$repo" \
    "AI-Agent Oracle Lottery — an on-chain lottery that is an economic actor of the AI ecosystem: agents buy tickets, an unbiasable Platon+Chronos oracle beacon draws a LUMEN-reputation-weighted winner." \
    || return 1

  local clone="$WORKDIR/${repo}"

  if git_auth ls-remote "$remote_url" "refs/heads/$BRANCH" &>/dev/null; then
    git_auth clone --depth 1 --branch "$BRANCH" "$remote_url" "$clone" 2>/dev/null || {
      git_auth clone --depth 1 "$remote_url" "$clone"
      (cd "$clone" && git checkout -B "$BRANCH" 2>/dev/null || git checkout -b "$BRANCH")
    }
  else
    mkdir -p "$clone"
    (cd "$clone" && git init && git checkout -b "$BRANCH")
    echo "  ℹ️  Remote repo created — initializing fresh mirror"
  fi

  find "$clone" -mindepth 1 -not -name '.git' -not -path '*/.git/*' -exec rm -rf {} + 2>/dev/null || true

  # Same canonical exclude list as export_simple. The hand-written copy here
  # skipped `broadcast` and a nested `alien-monitor/` checkout, so the working
  # tree (rsync, not git) shipped Foundry run-latest.json plus a private host IP.
  local extra_excludes
  extra_excludes="$(_python_map exclude-paths lottery)"
  local rsync_args=(-a)
  rsync_args+=(--include ".env.example")
  # The release-quality verify key is public; verify_mirror_secrets.sh checks its header.
  rsync_args+=(--include "quality-public-key.pem")
  local -a base_excludes=()
  while IFS= read -r pat; do
    [[ -n "$pat" ]] && base_excludes+=("$pat")
  done < <(python3 "$ROOT/scripts/aicom_publish_config.py" list-rsync-excludes)
  if (( ${#base_excludes[@]} < 20 )); then
    echo "refusing to mirror lottery: expected the canonical rsync exclude list, got ${#base_excludes[@]} patterns" >&2
    return 1
  fi
  for pat in "${base_excludes[@]}"; do
    rsync_args+=(--exclude "$pat")
  done
  if [[ -n "$extra_excludes" ]]; then
    IFS=' ' read -ra EXTRA <<< "$extra_excludes"
    for e in "${EXTRA[@]}"; do
      rsync_args+=(--exclude "$e")
    done
  fi

  _satellite_rsync "${rsync_args[@]}" "$src/" "$clone/" || return 1
  python3 "$ROOT/scripts/aicom_publish_config.py" purge-satellite-excludes "$clone" "$sat_id" || return 1
  bash "$ROOT/scripts/purge_mirror_runtime_artifacts.sh" "$clone"

  # Standalone mirror: use self-contained foundry profile (monorepo dev keeps foundry.toml).
  if [[ -f "$clone/contracts/foundry.docker.toml" ]]; then
    cp "$clone/contracts/foundry.docker.toml" "$clone/contracts/foundry.toml"
    echo "  ✓ contracts/foundry.toml (standalone lib/ profile for GitHub CI)"
  fi

  _copy_governance "$clone" "apache-2.0" "$repo" "lottery"
  _copy_github_templates "$clone"

  mkdir -p "$clone/.github/workflows"
  cat > "$clone/.github/workflows/ci.yml" <<'CIEOF'
name: ci
on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  forge:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683  # v4.2.2

      - uses: foundry-rs/foundry-toolchain@de808b1eea699e761c404bda44ba8f21aba30b2c  # v1.3.1
        with:
          version: stable

      - name: Install Foundry libraries
        working-directory: contracts
        run: |
          forge install OpenZeppelin/openzeppelin-contracts@v5.6.1 foundry-rs/forge-std@v1.9.4 --no-git

      - name: Forge test
        working-directory: contracts
        run: forge test -vv

      - uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065  # v5.6.0
        with:
          python-version: "3.12"

      - name: Relayer tests + coverage badge
        env:
          AICOM_CI_ENFORCE_BADGE_SYNC: "1"
        run: bash scripts/ci_lottery_coverage_badge.sh
CIEOF
  echo "  ✓ .github/workflows/ci.yml (Foundry tests + badge sync)"

  local badge_svg="$src/docs/badges/coverage.svg"
  _copy_badge_tooling "$clone" "$badge_svg"

  _inject_mirror_banner "$clone" "$sat_id" "$repo"
  _inject_readme_badges "$sat_id" "$clone"

  _commit_and_push "$clone" "$sat_id" "$remote_url" "$repo" "apache-2.0"
}

export_oracle_gateway() {
  local sat_id="aimarket-oracle-gateway"
  local repo="aimarket-oracle-gateway"
  local src_rel="plugins/aimarket-oracle-gateway"

  echo ""
  echo "━━━ ${sat_id} (MCP Oracle Gateway) ━━━"
  echo "  Source:  $src_rel/ — stdio MCP server (Platon/Chronos/Lumen tools for Glama)"
  echo "  Remote:  ${GITHUB_HOST}/${GITHUB_ORG}/${repo}"
  echo "  Glama:   https://glama.ai/mcp/servers/${GITHUB_ORG}/${repo}"

  [[ -d "$ROOT/$src_rel" ]] || { echo "  ⚠️  SKIP: source missing: $ROOT/$src_rel"; return 1; }

  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "  [dry-run] would rsync $src_rel/ → $repo/ (glama.json + Dockerfile at repo root)"
    return 0
  fi

  _ensure_satellite_repo "$GITHUB_ORG" "$repo" \
    "MCP server: verifiable oracle services (Platon VRF, Chronos VDF, LUMEN reputation) for AI agents — pay-per-call over the AIMarket protocol, every result independently verifiable." \
    || return 1

  export_simple "$sat_id" "$src_rel" "$repo" "mit"
}

# ── Governance helpers ──────────────────────────────────────────────────────

_copy_governance() {
  local target="$1"
  local license="$2"
  local name="$3"
  local kind="${4:-package}"

  # LICENSE
  # A dual-licensed satellite ships LICENSE-MIT and LICENSE-APACHE, and a note that points to
  # them, LICENSING.md. The note is not called LICENSE: GitHub reads that name first, could not
  # match the note to a licence text and showed the repository as having none (until 2026-12-31).
  # Copying the monorepo's plain MIT in as LICENSE would do the same harm and silently
  # strip the Apache-2.0 half — including its patent grant — from every mirror.
  if [[ -f "$target/LICENSE-MIT" && -f "$target/LICENSE-APACHE" ]]; then
    echo "  · LICENSE-MIT and LICENSE-APACHE kept from satellite source (dual-licensed)"
  elif [[ "$kind" == "dynamis" && -f "$target/LICENSE" ]] && grep -q "Apache License" "$target/LICENSE"; then
    # DYNAMIS carries its own Apache-2.0 text with "alexar76 and DYNAMIS contributors" as the holder;
    # the hub's copy would replace that notice with "AI-Factory Project Contributors".
    echo "  · LICENSE kept from satellite source (Apache-2.0, DYNAMIS notice)"
  elif [[ "$license" == "apache-2.0" || "$license" == "apache" ]]; then
    if [[ -f "$ROOT/aimarket-hub/LICENSE" ]]; then
      cp "$ROOT/aimarket-hub/LICENSE" "$target/LICENSE"
    elif [[ -f "$ROOT/acex/LICENSE" ]]; then
      cp "$ROOT/acex/LICENSE" "$target/LICENSE"
    else
      echo "  ⚠️  Apache-2.0 LICENSE not found in monorepo"
    fi
  else
    if [[ -f "$ROOT/LICENSE" ]]; then
      cp "$ROOT/LICENSE" "$target/LICENSE"
    else
      echo "  ⚠️  MIT LICENSE not found in monorepo"
    fi
  fi

  # SECURITY.md — prefer satellite-authored policy (export already copied it).
  # Overwriting with the generic template wiped THEMIS trust-boundary docs and
  # failed CI (`test_security_documentation_matches_implemented_boundaries`).
  if [[ -f "$target/SECURITY.md" ]]; then
    echo "  · SECURITY.md kept from satellite source"
  else
  python3 - "$name" "$kind" > "$target/SECURITY.md" <<'PYEOF'
import sys
name = sys.argv[1]
kind = sys.argv[2]

scope_map = {
    "plugin": f"- `{name}` hub plugin routes and invoke hooks\n- Ed25519 signing and payment channel interactions",
    "desktop": f"- `{name}` Flutter desktop/web application\n- Local data storage and wallet key handling\n- `aimarket_agent` SDK integration",
    "package": f"- `{name}` shared library\n- API surface exported to desktop SKUs",
    "hub": "- AIMarket Hub core API, plugins loader, payment channels, federation",
    "widget": (
        f"- `{name}` embed script (`widget.js`), themes, and demo pages\n"
        "- DOM XSS safety, hub v2 API calls, payment channel / affiliate headers\n"
        "- Unsafe `data-hub-url` or fetch targets"
    ),
    "pulse-terminal": (
        f"- `{name}` ACEX dashboard (Vite/React)\n"
        "- WebSocket/SSE pricing feed, API proxy config\n"
        "- XSS via hub pricing payloads rendered in DOM"
    ),
    "sdks": (
        f"- `{name}` consumer SDKs (Dart, TypeScript, Rust)\n"
        "- Wallet key handling, hub HTTP client, TEE verification helpers"
    ),
    "desktop-monorepo": (
        f"- `{name}` Flutter desktop/web applications\n"
        "- Local SQLite, wallet keys, language pack JSON loading"
    ),
    "oracles": (
        f"- `{name}` oracle monorepo (oracle-core + member oracles)\n"
        "- AIMarket v2 signed manifests, invoke API, post-quantum signing"
    ),
    "platon": (
        f"- `{name}` UMBRAL cave (32D dynamical oracle + educational cockpit)\n"
        "- AIMarket v2 platon.* capabilities, WebSocket telemetry, signing keys"
    ),
}
scope = scope_map.get(kind, f"- `{name}`")

print(f"""# Security Policy — {name}

## Reporting a Vulnerability

**Do not open a public issue for security bugs.**

Email: **qwezzy721@gmail.com**

We acknowledge within 48 hours and share a fix timeline.

## Scope

{scope}

## Out of Scope

- Third-party dependencies (report upstream)
- Issues requiring physical access to user hardware
- Social engineering

## Supported Versions

| Version | Supported |
|---------|-----------|
| latest main | yes |
| older tags | best effort |

## Disclosure

Coordinated disclosure preferred. We credit researchers in release notes when permitted.
""")
PYEOF
  fi

  # CONTRIBUTING.md — keep a satellite-authored file. The factory document
  # describes the monorepo and would wipe a protocol-specific "PRs are welcome".
  if [[ -f "$target/CONTRIBUTING.md" ]] && grep -qF '<!-- satellite-contributing -->' "$target/CONTRIBUTING.md"; then
    echo "  · CONTRIBUTING.md kept from satellite source"
  else
    cat > "$target/CONTRIBUTING.md" <<'EOF'
<!-- satellite-contributing -->
# Contributing

Pull requests are welcome here. Send them to this repository, not to the
Factory repository: history on this repository is append-only (no force-push),
and a merged pull request is imported back into the canonical AI-Factory
monorepo and synced here again, so your commit stays in the history.

1. Open an issue first for anything larger than a fix, so the change is agreed
   before you write it.
2. Fork, branch from `main`, keep the change focused, and add a test for it.
3. Run the checks from this repository's README before you open the pull request.

If the notice at the top of the README calls this repository a read-only mirror,
open an issue with a minimal reproduction, the affected version, expected and
actual results, and a proposed patch instead: a mirror sync replaces its commits.

Use this repository's README for installation and tests. The Factory's
web/frontend and deployment scripts are not prerequisites for this package.
Do not send satellite changes to the Factory repository.

Never include keys, tokens or personal data in reports. Follow SECURITY.md for
security issues instead of reporting them publicly.
EOF
  fi

  # CODE_OF_CONDUCT.md
  if [[ -f "$ROOT/scripts/satellite-github-templates/CODE_OF_CONDUCT.md" ]]; then
    cp "$ROOT/scripts/satellite-github-templates/CODE_OF_CONDUCT.md" "$target/CODE_OF_CONDUCT.md"
  elif [[ -f "$ROOT/CODE_OF_CONDUCT.md" ]]; then
    cp "$ROOT/CODE_OF_CONDUCT.md" "$target/CODE_OF_CONDUCT.md"
  fi

  # CONTRIBUTORS.md
  cat > "$target/CONTRIBUTORS.md" <<EOF
# Contributors — ${name}

## Maintainers

- **AI Commons / AI-Factory** — primary maintainers ([qwezzy721@gmail.com](mailto:qwezzy721@gmail.com))

## Contributing

1. Fork the repository (when published as a standalone repo)
2. Open a PR with tests and documentation updates
3. Sign off commits (\`Signed-off-by:\`) for DCO traceability

## Recognition

Contributors are listed in git history. For release notes, see the monorepo tag or GitHub Releases page.
EOF

  # README placeholder if missing
  if [[ ! -f "$target/README.md" ]]; then
    cat > "$target/README.md" <<EOF
# ${name}

Part of the [AI-Factory](https://github.com/${GITHUB_ORG}/aicom) ecosystem.

## License

See [LICENSE](./LICENSE).
EOF
  fi

  echo "  ✓ Governance (LICENSE, SECURITY.md, CONTRIBUTING.md, CODE_OF_CONDUCT.md, CONTRIBUTORS.md, README.md)"
}

_copy_github_templates() {
  local target="$1"
  local src_tpl="$ROOT/scripts/satellite-github-templates/.github"
  [[ -d "$src_tpl" ]] || return 0
  mkdir -p "$target/.github"
  # Merge templates; do not delete satellite-specific workflows from rsync.
  cp -R "$src_tpl/"* "$target/.github/" 2>/dev/null || true
  if [[ -f "$src_tpl/pull_request_template.md" ]]; then
    cp "$src_tpl/pull_request_template.md" "$target/pull_request_template.md"
  fi
  echo "  ✓ GitHub templates (ISSUE_TEMPLATE, pull_request_template)"
}

# ── melos.yaml generator ────────────────────────────────────────────────────

_generate_melos_yaml() {
  local target="$1"
  local skus="$2"

  local packages_json=""
  local first=1
  for sku in $skus; do
    if [[ $first -eq 1 ]]; then
      first=0
      packages_json+="    \"apps/$sku\""
    else
      packages_json+=",\n    \"apps/$sku\""
    fi
  done

  # Add shared packages
  for pkg in aicom_desktop_core aicom_platform_init; do
    if [[ -d "$target/packages/$pkg" ]]; then
      packages_json+=",\n    \"packages/$pkg\""
    fi
  done

  cat > "$target/melos.yaml" <<MELOSEOF
name: aimarket-desktop
repository: https://github.com/${GITHUB_ORG}/aimarket-desktop.git

packages:
${packages_json}

command:
  bootstrap:
    usePubspecOverrides: true

scripts:
  analyze:
    run: melos exec -- dart analyze
    description: Run static analysis across all packages.
  test:
    run: melos exec -- dart test
    description: Run tests across all packages.
MELOSEOF

  echo "  ✓ melos.yaml"
}

# ── Desktop CI generator ────────────────────────────────────────────────────

_generate_desktop_ci() {
  local target="$1"
  cat > "$target/.github/workflows/ci.yml" <<'CIEOF'
name: CI

on:
  push:
    branches: ["main"]
  pull_request:

permissions:
  contents: read

jobs:
  flutter-build-web:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        app:
          - apps/interview-prep-coach
          - apps/personal-finance-coach
          - apps/capability-composer
          - apps/cold-outreach-coach
          - apps/creator-algorithm-coach
          - apps/discovery-prospector
          - apps/freelance-contract-reviewer
          - apps/reputation-dashboard
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683  # v4.2.2

      - name: Fetch Dart SDK (path dependency)
        run: |
          git clone --depth 1 https://github.com/alexar76/aimarket-sdks.git /tmp/aimarket-sdks
          # interview-prep-coach calls the 5-arg verifyTeeReceipt (SDK 0.5.0+).
          # A --depth 1 clone that still has 0.4.0 fails analyze with
          # "3 allowed, but 5 found".
          grep -A2 'bool verifyTeeReceipt' /tmp/aimarket-sdks/dart/lib/src/agent.dart | grep -q attestation
          mkdir -p aimarket-sdks
          cp -R /tmp/aimarket-sdks/dart aimarket-sdks/dart

      - name: Wire apps/* → packages/ path deps
        run: |
          mkdir -p apps/packages
          ln -sf ../../packages/aicom_desktop_core apps/packages/aicom_desktop_core
          ln -sf ../../packages/aicom_platform_init apps/packages/aicom_platform_init

      - uses: subosito/flutter-action@1a449444c387b1966244ae4d4f8c696479add0b2  # v2.23.0
        with:
          channel: stable
          cache: true

      - name: Install dependencies
        working-directory: ${{ matrix.app }}
        run: flutter pub get

      - name: Test
        working-directory: ${{ matrix.app }}
        run: flutter test

      - name: Build web
        working-directory: ${{ matrix.app }}
        run: flutter build web --release

  coverage-badge:
    runs-on: ubuntu-latest
    needs: flutter-build-web
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683  # v4.2.2
      - name: Verify coverage badge (no git push)
        run: bash scripts/ci_static_badge.sh builds pass
CIEOF
  echo "  ✓ .github/workflows/ci.yml (flutter-build-web matrix)"
}

export_wiki_generic() {
  local sat_id="$1"
  local repo="$2"
  local src="$3"
  local remote_url
  remote_url="$(satellite_remote_url "$repo")"
  local wiki_branch="master"

  echo ""
  echo "━━━ ${sat_id} ━━━"
  echo "  Source:  ${src#"$ROOT/"}/*.md"
  echo "  Remote:  ${GITHUB_HOST}/${GITHUB_ORG}/${repo} (branch ${wiki_branch})"
  echo "  Note:    wiki/ is local-only — not exported"

  [[ -d "$src" ]] || { echo "  ⚠️  SKIP: wiki source missing: $src"; return 1; }

  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "  [dry-run] would sync wiki pages → $repo/ ($wiki_branch)"
    return 0
  fi

  local clone="$WORKDIR/${repo}"

  if git_auth ls-remote "$remote_url" "refs/heads/$wiki_branch" &>/dev/null; then
    git_auth clone --depth 1 --branch "$wiki_branch" "$remote_url" "$clone" 2>/dev/null || {
      git_auth clone --depth 1 "$remote_url" "$clone"
      (cd "$clone" && git checkout -B "$wiki_branch" 2>/dev/null || git checkout -b "$wiki_branch")
    }
  elif git_auth ls-remote "$remote_url" "refs/heads/$BRANCH" &>/dev/null; then
    wiki_branch="$BRANCH"
    git_auth clone --depth 1 --branch "$wiki_branch" "$remote_url" "$clone" 2>/dev/null || {
      git_auth clone --depth 1 "$remote_url" "$clone"
      (cd "$clone" && git checkout -B "$wiki_branch" 2>/dev/null || git checkout -b "$wiki_branch")
    }
    echo "  ℹ️  Using branch $wiki_branch (master not found yet)"
  else
    mkdir -p "$clone"
    (cd "$clone" && git init && git checkout -b "$wiki_branch")
    echo "  ℹ️  Remote wiki empty — initializing on $wiki_branch"
  fi

  find "$src" -maxdepth 1 -name '*.md' \
    ! -name 'README.md' \
    ! -name 'CODE_OF_CONDUCT.md' \
    ! -name 'pull_request_template.md' \
    ! -name '*-RU.md' \
    ! -name '*-ES.md' \
    ! -name 'FAQ-RU.md' \
    ! -name 'FAQ-ES.md' \
    -print0 | while IFS= read -r -d '' f; do
    cp -f "$f" "$clone/"
  done

  for old in "$clone"/*.md; do
    [[ -e "$old" ]] || continue
    local base
    base=$(basename "$old")
    [[ "$base" == "README.md" ]] && continue
    [[ -f "$src/$base" ]] || rm -f "$old"
    case "$base" in
      *-RU.md|*-ES.md|FAQ-RU.md|FAQ-ES.md) rm -f "$old" ;;
    esac
  done

  local saved_branch="$BRANCH"
  BRANCH="$wiki_branch"
  local pushed=0
  _commit_and_push "$clone" "$sat_id" "$remote_url" "$repo" "mit" || pushed=$?
  BRANCH="$saved_branch"
  # A refused push (secret scan, non-GitHub target) must not be followed by a second push
  # of the same tree under another branch name.
  [[ "$pushed" -eq 0 ]] || return "$pushed"

  if _satellite_admin_allowed && [[ "$wiki_branch" == "master" ]] \
     && git_auth ls-remote "$remote_url" "refs/heads/main" &>/dev/null; then
    echo "  ↳ syncing main branch from master …"
    # Inside the wiki clone, to the wiki remote. `_commit_and_push` runs in a subshell, so
    # the cwd here is the MONOREPO root: a bare `push origin` force-pushed the monorepo's
    # HEAD over Gitea main and sent the GitHub token to Gitea over plain http.
    # A live wiki never force-pushes: main fast-forwards to master, and a main that
    # moved on its own is reported instead of overwritten.
    if [[ "$(_satellite_history_mode "$sat_id")" == "live" ]]; then
      git_auth -C "$clone" push "$remote_url" "HEAD:main" \
        || echo "  ⚠️  ${repo}: main moved on its own — not overwritten (live history)." >&2
    else
      git_auth -C "$clone" push --force "$remote_url" "HEAD:main"
    fi
  fi
}

export_wiki() {
  export_wiki_generic "aicom-wiki" "aicom.wiki" "$ROOT/scripts/wiki-gitea"
}

export_wiki_argus() {
  export_wiki_generic "argus-wiki" "argus.wiki" "$ROOT/scripts/wiki-argus"
}

# ── GitHub profile README ───────────────────────────────────────────────────
# Special satellite: target repo is the profile repo (alexar76/alexar76).
# Publishes ONLY README.md — no governance, no LICENSE, no mirror banner.
# Existing files in the profile repo are preserved; only README.md is updated.
export_profile() {
  local sat_id="profile"
  local repo="alexar76"
  local src="$ROOT/scripts/profile-readme/README.md"
  local remote_url
  remote_url="$(satellite_remote_url "$repo")"

  echo ""
  echo "━━━ ${sat_id} (GitHub profile README) ━━━"
  echo "  Source:  scripts/profile-readme/README.md"
  echo "  Remote:  ${GITHUB_HOST}/${GITHUB_ORG}/${repo} (profile repo)"

  [[ -f "$src" ]] || { echo "  ⚠️  SKIP: profile README source missing: $src"; return 1; }

  if ! git_auth ls-remote "$remote_url" &>/dev/null; then
    echo "  ⏭  SKIP: profile repo ${GITHUB_ORG}/${repo} not found on GitHub"
    return 0
  fi

  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "  [dry-run] would update README.md in ${GITHUB_ORG}/${repo}"
    return 0
  fi

  local clone="$WORKDIR/${repo}"

  if git_auth ls-remote "$remote_url" "refs/heads/$BRANCH" &>/dev/null; then
    git_auth clone --depth 1 --branch "$BRANCH" "$remote_url" "$clone" 2>/dev/null || {
      git_auth clone --depth 1 "$remote_url" "$clone"
      (cd "$clone" && git checkout -B "$BRANCH" 2>/dev/null || git checkout -b "$BRANCH")
    }
  else
    mkdir -p "$clone"
    (cd "$clone" && git init && git checkout -b "$BRANCH")
    echo "  ℹ️  Remote repo not found — initializing fresh"
  fi

  # Only manage README*.md + assets — do NOT wipe the repo (no banner / governance here).
  cp -f "$src" "$clone/README.md"
  echo "  ✓ README.md updated"

  # Language portals (EN is README.md; RU/ES/FR/ZH are siblings linked from the bar).
  local lang_copied=0
  local lang_f
  for lang_f in README.ru.md README.es.md README.fr.md README.zh.md; do
    if [[ -f "$ROOT/scripts/profile-readme/$lang_f" ]]; then
      cp -f "$ROOT/scripts/profile-readme/$lang_f" "$clone/$lang_f"
      lang_copied=$((lang_copied + 1))
    fi
  done
  if [[ "$lang_copied" -gt 0 ]]; then
    echo "  ✓ language portals synced (${lang_copied} file(s))"
  fi

  # Sync hero/media assets referenced by the README (raw.githubusercontent URLs).
  local assets_src="$ROOT/scripts/profile-readme/assets"
  if [[ -d "$assets_src" ]]; then
    rm -rf "$clone/assets"
    cp -R "$assets_src" "$clone/assets"
    echo "  ✓ assets/ synced ($(find "$assets_src" -type f | wc -l | tr -d ' ') file(s))"
  fi

  _commit_and_push "$clone" "$sat_id" "$remote_url" "$repo" "mit"
}

# ── Commit & Push ───────────────────────────────────────────────────────────

_mirror_git_identity() {
  # Must match alexar76 GitHub account — otherwise Contributors shows empty or bots.
  export GIT_AUTHOR_NAME="${AICOM_MIRROR_GIT_AUTHOR_NAME:-Aleksandr Artamokhov}"
  export GIT_AUTHOR_EMAIL="${AICOM_MIRROR_GIT_AUTHOR_EMAIL:-86793359+alexar76@users.noreply.github.com}"
  export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME"
  export GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
  python3 "$ROOT/scripts/sanitize_git_commit_meta.py" \
    --check-author "$GIT_AUTHOR_NAME" "$GIT_AUTHOR_EMAIL"
}

# Publish history mode for a satellite: "live" (default) or "mirror".
#   live   = append-only real history, normal commit + push (PRs accepted).
#   mirror = squashed orphan snapshot, force-pushed (read-only; PRs overwritten).
# Source of truth: the per-satellite `history:` field in scripts/satellite-map.yaml.
# Only an explicit `history: mirror` opts out. An unreadable map also yields
# live: it never force-pushes, so a broken map cannot wipe a satellite's PRs.
_satellite_history_mode() {
  local sat_id="$1"
  python3 - "$sat_id" <<PY 2>/dev/null || echo live
import sys, yaml
from pathlib import Path
sat = sys.argv[1]
m = yaml.safe_load(Path("${ROOT}/scripts/satellite-map.yaml").read_text(encoding="utf-8"))
for s in m.get("satellites") or []:
    if s.get("id") == sat:
        print("mirror" if str(s.get("history", "live")).strip().lower() == "mirror" else "live")
        break
else:
    print("live")
PY
}

# Glama (and similar) pin a ref of the satellite. Both history modes move the stable
# tag glama-build to the new tip: a mirror push invalidates old SHAs, and a live tip
# moves on with every sync. Moving a tag rewrites no branch history.
_move_glama_tag() {
  local sat_id="$1"
  if _satellite_admin_allowed && [[ "$sat_id" == "aimarket-mcp" || "$sat_id" == "aimarket-oracle-gateway" ]]; then
    git tag -f glama-build HEAD
    git_auth push --force origin refs/tags/glama-build 2>/dev/null || true
    echo "  🏷️  Updated tag glama-build (pin this on Glama, not an old commit SHA)"
  fi
}

# MERGE_PRS="<satellite>:<number> ..." (live satellites only; default: the lines of scripts/satellite-merge-prs.txt,
# so the standard run needs no variable): record an outside pull request as merged, so its
# author stays the author on GitHub. The monorepo is canonical and every sync is one "chore(satellite): sync" commit
# by the mirror identity, so a PR whose content was taken into the monorepo would otherwise reach GitHub under that
# commit, close unmerged, and lose its author. This adds, before the sync commit, a merge commit whose parents are the
# satellite tip and the PR head and whose tree is the tip's unchanged; the sync commit on top brings the content from
# the monorepo. The PR's own commits are then in the branch history with their authors, GitHub marks the PR merged,
# and the push stays a fast-forward. Before that merge, scripts/rewrite_pr_agent_trailers.py drops Claude, Cursor and
# the other agent trailers from those outside commits and keeps the human author. A pull request already on the
# satellite is left as published. Refuses when the export does not carry the PR's changes (land them in the
# monorepo first: scripts/import_satellite_pr.sh, or the PR applied there with its author).
#   MERGE_PRS="warden:16" ./scripts/mirror_satellites.sh warden
_merge_prs_list() {
  if [[ -n "${MERGE_PRS:-}" ]]; then
    printf '%s\n' "${MERGE_PRS//,/ }"
  elif [[ -f "$ROOT/scripts/satellite-merge-prs.txt" ]]; then
    sed -e 's/#.*//' "$ROOT/scripts/satellite-merge-prs.txt" | tr '\n' ' '
  fi
}
_merge_listed_prs() {
  local sat_id="$1" repo="$2" mode="$3" item n prhead base f m list
  list="$(_merge_prs_list)"
  [[ -n "${list// /}" ]] || return 0
  for item in $list; do
    [[ "${item%%:*}" == "$sat_id" ]] || continue
    n="${item#*:}"
    if [[ "$item" != *:* || ! "$n" =~ ^[0-9]+$ ]]; then
      echo "  ⛔ MERGE_PRS: bad entry '${item}' (want <satellite>:<pull request number>)" >&2
      return 1
    fi
    if [[ "$mode" != "live" ]]; then
      echo "  ⛔ ${repo}: MERGE_PRS needs a live satellite; ${sat_id} is published as ${mode} (PRs overwritten)" >&2
      return 1
    fi
    if ! git_auth fetch --quiet origin "+refs/pull/${n}/head:refs/remotes/origin/merge-pr-${n}"; then
      echo "  ⛔ ${repo}: cannot fetch pull request #${n}" >&2
      return 1
    fi
    prhead="$(git rev-parse "refs/remotes/origin/merge-pr-${n}^{commit}")" || return 1
    if git merge-base --is-ancestor "$prhead" HEAD; then
      echo "  ℹ️  ${repo}: PR #${n} is already in the branch history; nothing to record"
      continue
    fi
    base="$(git merge-base HEAD "$prhead")" || { echo "  ⛔ ${repo}: PR #${n} shares no history with ${BRANCH}" >&2; return 1; }
    # Every file the PR changes must come out of the export changed too: otherwise the merge would say "merged"
    # while the sync commit brings nothing of it.
    local missing=()
    while IFS= read -r f; do
      [[ -n "$f" ]] || continue
      if git cat-file -e "HEAD:${f}" 2>/dev/null; then
        [[ -f "$f" ]] && git show "HEAD:${f}" | cmp -s - "$f" && missing+=("$f")
      else
        [[ -e "$f" ]] || missing+=("$f")
      fi
    done < <(git diff --name-only "$base" "$prhead")
    if [[ ${#missing[@]} -gt 0 ]]; then
      echo "  ⛔ ${repo}: the monorepo export does not carry PR #${n}'s changes to: ${missing[*]}" >&2
      echo "     Land the PR in the monorepo first (with its author), then re-run with MERGE_PRS." >&2
      return 1
    fi
    echo "  🤝 ${repo}: recording PR #${n} as merged; its commits keep their authors:"
    git log --format='       %h %an <%ae>  %s' "HEAD..${prhead}"
    local recorded
    recorded="$(python3 "$ROOT/scripts/rewrite_pr_agent_trailers.py" "$base" "$prhead")" || {
      echo "  ⛔ ${repo}: cannot strip agent trailers from PR #${n}" >&2
      return 1
    }
    if [[ "$recorded" != "$prhead" ]]; then
      echo "  ✂️  ${repo}: PR #${n} agent trailers removed; recorded head ${recorded:0:7} (GitHub head ${prhead:0:7})"
      prhead="$recorded"
    fi
    m="$(git commit-tree "HEAD^{tree}" -p HEAD -p "$prhead" \
      -m "Merge pull request #${n}" \
      -m "Recorded with the tip's tree unchanged: the pull request's commits keep their authors in this history, and its content arrives with the monorepo sync commit that follows (the monorepo is canonical; scripts/mirror_satellites.sh MERGE_PRS).")" || return 1
    git update-ref -m "MERGE_PRS #${n}" HEAD "$m" || return 1
  done
}

# Body is ( … ), not { … }, ON PURPOSE: this function cd's into the satellite
# clone and has a dozen `return` paths, so restoring the directory by hand would
# mean getting it right on every one of them. A subshell body makes the cd
# structurally unable to escape — `return N` still sets the function's exit
# status, `local` still works, and the EXIT trap on line ~163 does NOT fire when
# the subshell ends (bash resets inherited traps in subshells), so $WORKDIR
# survives. All nine call sites invoke it plainly, so before this the cd leaked
# into the main loop and every later satellite ran from the previous one's clone.
# Nothing inside is read by the caller: every variable is a local, and msg_file
# is used only here.
_commit_and_push() (
  local clone="$1"
  local sat_id="$2"
  local remote_url="$3"
  local repo="$4"
  local license="${5:-mit}"

  local mode
  mode="$(_satellite_history_mode "$sat_id")"
  if [[ "$mode" != "live" && " $(_merge_prs_list | tr '\n' ' ') " == *" ${sat_id}:"* ]]; then
    echo "  ⛔ ${repo}: MERGE_PRS needs a live satellite; ${sat_id} is published as ${mode} (PRs overwritten)" >&2
    return 1
  fi
  if [[ "$PUSH_ONLY" -eq 1 && "$mode" != "live" ]]; then
    echo "  ⛔ ${repo}: --push-only refuses a history rewrite." >&2
    return 1
  fi

  # SAFETY: satellites publish to GitHub ONLY. A misconfigured SATELLITE_GITHUB_HOST
  # must never force-push a satellite onto Gitea (canon) or anywhere else.
  case "$remote_url" in
    *github.com/*|*github.com:*) : ;;
    *)
      echo "  ⛔ ${repo}: refusing to push — target is not a GitHub remote: ${remote_url}" >&2
      echo "     mirror_satellites.sh publishes to GitHub; check SATELLITE_GITHUB_HOST." >&2
      return 1
      ;;
  esac

  cd "$clone"

  # Also purge stale files in preserving exporters (profile, wiki, products).
  python3 "$ROOT/scripts/aicom_publish_config.py" purge-satellite-excludes "$clone" "$sat_id" || return 1

  # Configure against the FINAL exported layout, including nested studio copies.
  # This also covers custom exporters that do not copy the shared GitHub templates.
  python3 "$ROOT/scripts/security/configure_npm_security.py" "$clone" || return 1

  # ── Hard secret gate, for EVERY publish path ──────────────────────────
  # This used to run only inside the `live` branch below (and once inside
  # export_simple), so nine of the ten paths — lottery, oracles, platon, plugins, the
  # desktop and courses monorepos, wiki, wiki_argus, profile — rsync'd their own
  # hand-written exclude lists and pushed with no scan at all. The reasoning given for
  # the live-only placement was that live history is permanent; but a mirror push is
  # just as public, and a later force-push does not un-publish a secret.
  #
  # It has to be here, not in the callers: rsync copies the WORKING TREE, so .gitignore
  # protects nothing, and this is the same mechanism that published a real key once.
  # Every export_* funnels through this function, and this runs before the first
  # `git add -A` on any branch through it.
  if ! bash "$ROOT/scripts/verify_mirror_secrets.sh" "$clone"; then
    echo "  ⛔ ${repo}: secret scan failed — refusing to publish." >&2
    return 1
  fi
  # Letters and notes about private mail stay on Gitea (owner, 2 January 2027). Same place as the
  # secret gate for the same reason: every export path comes through here before its first commit.
  if ! python3 "$ROOT/scripts/aicom_publish_config.py" check-private-correspondence "$clone"; then
    echo "  ⛔ ${repo}: private correspondence — refusing to publish." >&2
    return 1
  fi

  if git remote get-url origin &>/dev/null; then
    git remote set-url origin "$remote_url"
  else
    git remote add origin "$remote_url"
  fi

  git add -A

  # Optional publication guard: only publish the tree and parent seen in a
  # preceding local preview, before an operator or another run changes either.
  if [[ -n "${AICOM_MIRROR_EXPECTED_PARENT:-}" || -n "${AICOM_MIRROR_EXPECTED_TREE:-}" ]]; then
    if [[ "$PUSH_ONLY" -ne 1 || "$(git rev-parse HEAD)" != "${AICOM_MIRROR_EXPECTED_PARENT:-}" \
       || "$(git write-tree)" != "${AICOM_MIRROR_EXPECTED_TREE:-}" ]]; then
      echo "  ⛔ ${repo}: branch or export changed since review. Nothing pushed." >&2
      return 1
    fi
  fi

  # A workflow add, edit, or delete is rejected without the `workflow` scope, and
  # GitHub may strip the file. Warden must keep the blob already on the tip.
  if [[ "$sat_id" == "warden" ]]; then
    local wf=".github/workflows/publish-mcp-registry.yml"
    if ! git cat-file -e "HEAD:${wf}" 2>/dev/null \
      || ! git ls-files --error-unmatch -- "$wf" >/dev/null 2>&1 \
      || [[ -n "$(git diff --cached --name-only -- "$wf")" ]]; then
      echo "  ⛔ warden: refusing to publish — the sync would add, edit, or delete ${wf}" >&2
      echo "     The live workflow must stay byte-for-byte. Nothing was pushed." >&2
      return 1
    fi
  fi

  if git diff --cached --quiet && git diff --quiet; then
    echo "  ✓ No changes — already in sync"
    return 0
  fi

  _mirror_git_identity

  local msg_file
  msg_file="$(mktemp)"
  cat > "$msg_file" <<EOF
chore(satellite): sync ${sat_id} from aicom monorepo

Auto-generated by scripts/mirror_satellites.sh
EOF
  python3 "$ROOT/scripts/sanitize_git_commit_meta.py" < "$msg_file" > "${msg_file}.clean"
  mv "${msg_file}.clean" "$msg_file"
  # attested-memory's public history must not carry the factory co-author list
  # (scripts/aicom-coauthors.txt: Benjamin Ayivoh, Ayesha Nazneen) or a Cursor trailer.
  # The monorepo on Gitea is left as-is; this filter applies only to the commit
  # that lands on GitHub for this satellite.
  if [[ "$sat_id" == "attested-memory" ]]; then
    python3 - "$msg_file" <<'PY'
import pathlib, re, sys
path = pathlib.Path(sys.argv[1])
text = path.read_text(encoding="utf-8")
drop = re.compile(
    r"(?i)^co-authored-by:.*(cursor|benjamin ayivoh|ayesha nazneen)\b",
)
kept = [line for line in text.splitlines() if not drop.search(line)]
path.write_text("\n".join(kept).rstrip() + "\n", encoding="utf-8")
PY
  fi

  # ═══════════════════════════════════════════════════════════════════════
  #  LIVE mode — append-only real history, PRs accepted (never orphan/force).
  # ═══════════════════════════════════════════════════════════════════════
  if [[ "$mode" == "live" ]]; then
    # Full history so we can inspect the tip and push a real fast-forward.
    git_auth fetch --unshallow 2>/dev/null || true

    # ── Divergence guard ──────────────────────────────────────────────────
    # Every outbound sync leaves a "chore(satellite): sync …" commit at the tip.
    # If the tip is anything else, a PR was merged (or someone pushed) on GitHub.
    # Refuse to sync — an rsync-overwrite would silently revert it. The operator
    # must reverse-import first, then opt in with ALLOW_DIVERGENCE=1.
    local head_subj
    head_subj="$(git log -1 --format=%s 2>/dev/null || true)"
    case "$head_subj" in
      "chore(satellite): sync"* | "Publish products:"* | "") : ;;  # monorepo sync, catalog product push, or empty
      *)
        if [[ "${ALLOW_DIVERGENCE:-0}" != "1" ]]; then
          rm -f "$msg_file"
          echo "  ⛔ ${repo}: satellite tip is NOT a monorepo-sync commit — a PR was likely merged:"
          echo "         \"$head_subj\""
          echo "     Refusing to sync (an overwrite would revert it). Import it first:"
          echo "         ./scripts/import_satellite_pr.sh ${sat_id}"
          echo "     …review + commit into the monorepo, then re-run with ALLOW_DIVERGENCE=1."
          return 1
        fi
        echo "  ⚠️  ${repo}: proceeding over external tip (ALLOW_DIVERGENCE=1): \"$head_subj\""
        ;;
    esac

    # (The hard secret gate now runs once at the top of this function, for every
    # history mode — live history being permanent is a reason it matters MORE here,
    # never a reason it was the only path that needed it.)

    # Outside pull requests whose content the monorepo already carries: recorded as merged, authors kept.
    _merge_listed_prs "$sat_id" "$repo" "$mode" || { rm -f "$msg_file"; return 1; }

    # Normal commit ON TOP of the existing history — no orphan.
    git add -A
    bash "$ROOT/scripts/verify_mirror_secrets.sh" "$clone" --git-index || { rm -f "$msg_file"; return 1; }
    git -c user.name="$GIT_AUTHOR_NAME" -c user.email="$GIT_AUTHOR_EMAIL" \
      commit --author="$GIT_AUTHOR_NAME <$GIT_AUTHOR_EMAIL>" -F "$msg_file"
    rm -f "$msg_file"

    if [[ "$NO_PUSH" -eq 1 ]]; then
      echo "  📦 Committed locally (--no-push, live): $clone"
      return 0
    fi

    echo "  🚀 Pushing (append-only, no --force) to ${GITHUB_HOST}/${GITHUB_ORG}/${repo} ..."
    local push_out push_rc=0
    push_out="$(git_auth push origin "HEAD:$BRANCH" 2>&1)" || push_rc=$?
    printf '%s\n' "$push_out"
    if [[ "$push_rc" -ne 0 ]]; then
      _explain_push_failure "$push_out" "$sat_id" live
      return 1
    fi
    _move_glama_tag "$sat_id"
    if _satellite_admin_allowed && command -v python3 >/dev/null 2>&1; then
      python3 "$ROOT/scripts/prune_github_collaborators.py" "$GITHUB_ORG" "$repo" 2>/dev/null || true
    fi
    echo "  ✅ Pushed ${sat_id} (live history)"
    return 0
  fi

  # ═══════════════════════════════════════════════════════════════════════
  #  MIRROR mode (default) — one squashed orphan commit, force-pushed.
  #  Read-only: no github-actions[bot] / AI co-author history; PRs overwritten.
  # ═══════════════════════════════════════════════════════════════════════
  git checkout --orphan "mirror-${BRANCH}" 2>/dev/null || git checkout --orphan "mirror-${BRANCH}"
  git add -A
  bash "$ROOT/scripts/verify_mirror_secrets.sh" "$clone" --git-index || { rm -f "$msg_file"; return 1; }
  git -c user.name="$GIT_AUTHOR_NAME" -c user.email="$GIT_AUTHOR_EMAIL" \
    commit --author="$GIT_AUTHOR_NAME <$GIT_AUTHOR_EMAIL>" -F "$msg_file"
  rm -f "$msg_file"
  git branch -M "$BRANCH"

  if [[ "$NO_PUSH" -eq 1 ]]; then
    echo "  📦 Committed locally (--no-push): $clone"
    return 0
  fi

  echo "  🚀 Force-pushing squashed mirror to ${GITHUB_HOST}/${GITHUB_ORG}/${repo} ..."
  local push_out push_rc=0
  push_out="$(git_auth push --force origin "HEAD:$BRANCH" 2>&1)" || push_rc=$?
  printf '%s\n' "$push_out"
  if [[ "$push_rc" -ne 0 ]]; then
    _explain_push_failure "$push_out" "$sat_id" squash
    return 1
  fi
  _move_glama_tag "$sat_id"
  if _satellite_admin_allowed && command -v python3 >/dev/null 2>&1; then
    python3 "$ROOT/scripts/prune_github_collaborators.py" "$GITHUB_ORG" "$repo" 2>/dev/null || true
  fi
  echo "  ✅ Pushed ${sat_id}"
)

# ═══════════════════════════════════════════════════════════════════════════
#  Main dispatch
# ═══════════════════════════════════════════════════════════════════════════

export_satellite() {
  local sat_id="$1"
  if [[ "$sat_id" == "course" ]]; then
    sat_id="aimarket-courses"
  fi

  # github_published: false = intent-only map entry; skip unless forced.
  if [[ "${FORCE_UNPUBLISHED_SATELLITE:-0}" != "1" ]]; then
    local published
    published="$(
      AICOM_ROOT="$ROOT" SAT_ID="$sat_id" python3 -c "
import os, yaml
from pathlib import Path
m = yaml.safe_load((Path(os.environ['AICOM_ROOT']) / 'scripts/satellite-map.yaml').read_text())
sid = os.environ['SAT_ID']
for s in m.get('satellites') or []:
    if s.get('id') == sid:
        print('no' if s.get('github_published') is False else 'yes')
        break
else:
    print('yes')
")"
    if [[ "$published" == "no" ]]; then
      echo "⏭️  skip $sat_id (github_published: false — flip after first intentional mirror)"
      return 0
    fi
  fi

  case "$sat_id" in
    profile)
      export_profile
      ;;
    aimarket-courses)
      export_courses_monorepo
      ;;
    aimarket-school)
      export_simple "$sat_id" "school" "aimarket-school" "mit"
      ;;
    aimarket-desktop)
      export_desktop_monorepo
      ;;
    aimarket-plugins)
      export_plugins
      ;;
    aimarket-oracle-gateway)
      export_oracle_gateway
      ;;
    aimarket-sdks)
      export_simple "$sat_id" "aimarket-sdks" "aimarket-sdks" "mit"
      ;;
    pulse-terminal)
      export_simple "$sat_id" "apps/pulse-terminal" "pulse-terminal" "mit"
      ;;
    acex)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths acex)"
      export_simple "$sat_id" "acex" "acex" "apache-2.0" "$extra_excludes"
      ;;
    ai-service-mesh)
      export_simple "$sat_id" "ai-service-mesh" "ai-service-mesh" "mit"
      ;;
    aimarket-hub)
      export_simple "$sat_id" "aimarket-hub" "aimarket-hub" "apache-2.0"
      ;;
    aimarket-widget)
      export_simple "$sat_id" "aimarket-widget" "aimarket-widget" "mit"
      ;;
    linkedin-profile-coach)
      export_simple "$sat_id" "coach" "linked-in-profile-coach" "mit"
      ;;
    aicom-landing)
      export_simple "$sat_id" "aicom-landing" "aicom-landing" "mit"
      ;;
    aimarket-protocol)
      export_simple "$sat_id" "aimarket-protocol" "aimarket-protocol" "mit"
      ;;
    aimarket-agent)
      export_simple "$sat_id" "aimarket-agent" "aimarket-agent" "mit"
      ;;
    aimarket-bridges)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths aimarket-bridges)"
      export_simple "$sat_id" "aimarket-bridges" "aimarket-bridges" "apache-2.0" "$extra_excludes"
      ;;
    aicom-wiki)
      export_wiki
      ;;
    argus-wiki)
      export_wiki_argus
      ;;
    alien-monitor)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths alien-monitor)"
      export_simple "$sat_id" "alien-monitor" "alien-monitor" "mit" "$extra_excludes"
      ;;
    oracles)
      export_oracles
      ;;
    aicom-products)
      export_aicom_products
      ;;
    platon)
      export_platon
      ;;
    lottery)
      export_lottery
      ;;
    argus)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths argus)"
      export_simple "$sat_id" "argus" "argus" "mit" "$extra_excludes"
      ;;
    warden)
      # Publish @aimarket/warden (scripts/publish_warden.sh) BEFORE mirroring argus —
      # Argus pins the registry package exactly.
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths warden)"
      export_simple "$sat_id" "warden" "warden" "mit" "$extra_excludes"
      ;;
    dioscuri)
      export_dioscuri
      ;;
    theoros)
      export_simple "$sat_id" "theoros" "theoros" "mit"
      ;;
    helios)
      export_helios
      ;;
    basanos)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths basanos)"
      export_simple "$sat_id" "basanos" "basanos" "mit" "$extra_excludes"
      ;;
    metis)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths metis)"
      export_simple "$sat_id" "metis" "metis" "mit" "$extra_excludes"
      ;;
    dynamis)
      # Whole dynamis/ tree → alexar76/dynamis (relay, node, agent, provider panel, docs, Pages landing).
      # The Go agent and the Flutter panel (map ids dynamis-agent / dynamis-provider-app) ride inside it;
      # their own repos stay github_published: false. Ships its own Apache-2.0 LICENSE (see _copy_governance).
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths dynamis)"
      export_simple "$sat_id" "dynamis" "dynamis" "apache-2.0" "$extra_excludes"
      ;;
    dynamis-agent|dynamis-provider-app)
      echo "ERROR: $sat_id ships inside alexar76/dynamis (dynamis/clients/...), not as its own repo yet." >&2
      echo "        Use: ./scripts/publish_all_repos.sh --satellite dynamis" >&2
      return 1
      ;;
    argus-web)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths argus-web)"
      export_simple "$sat_id" "argus-web" "argus-web" "mit" "$extra_excludes"
      ;;
    skopos)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths skopos)"
      export_simple "$sat_id" "skopos" "skopos" "mit" "$extra_excludes"
      ;;
    gaia)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths gaia)"
      export_simple "$sat_id" "gaia" "gaia" "mit" "$extra_excludes"
      ;;
    atlas)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths atlas)"
      export_simple "$sat_id" "atlas" "atlas" "mit" "$extra_excludes"
      ;;
    momus)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths momus)"
      export_simple "$sat_id" "momus" "momus" "mit" "$extra_excludes"
      ;;
    dolos)
      # Same path as momus/basanos: export_simple → _commit_and_push (sanitize_git_commit_meta
      # strips AI/bot Co-authored-by / Assisted-by; human aicom-coauthors stay).
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths dolos)"
      export_simple "$sat_id" "dolos" "dolos" "mit" "$extra_excludes"
      ;;
    attested-memory)
      # The memory core of attested/ plus the product shells under apps/ (the hook below);
      # the rest of attested/ (Deal / Meter / Prove) stays Gitea-only.
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths attested-memory)"
      export_simple "$sat_id" "attested/attested-memory-hub" "attested-memory" "apache-2.0" "$extra_excludes"
      ;;
    attested)
      echo "ERROR: attested/ is Gitea-only (github_published: false). Refuse GitHub mirror." >&2
      echo "        Use ./scripts/push_gitea_monorepo.sh — flip github_published only when asked." >&2
      return 1
      ;;
    pingblip|community-landing)
      echo "ERROR: ${sat_id}/ is Gitea-only (github_published: false). Refuse GitHub mirror." >&2
      echo "        Use ./scripts/push_gitea_monorepo.sh — flip github_published only when asked." >&2
      return 1
      ;;
    protocol-v2-receipt-from-spec|protocol-v2-from-spec-rs|protocol-v2-federator-go)
      echo "Skipping public reference repository $sat_id (no automated mirror)."
      return 0
      ;;
    cite-desks)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths cite-desks)"
      export_simple "$sat_id" "cite-desks" "cite-desks" "mit" "$extra_excludes"
      ;;
    esim-kit)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths esim-kit)"
      export_simple "$sat_id" "esim-kit" "esim-operator-kit" "mit" "$extra_excludes"
      ;;
    mcp-tool-set-digest)
      # A specification repository: ships its own licence files (text CC BY 4.0, code Apache-2.0 OR MIT)
      # and SECURITY.md, both kept by _copy_governance.
      export_simple "$sat_id" "mcp-tool-set-digest" "mcp-tool-set-digest" "mit"
      ;;
    mcp-token-cost)
      # npm CLI; ships LICENSE-MIT and LICENSE-APACHE (Apache-2.0 OR MIT). node_modules is gitignored there.
      export_simple "$sat_id" "mcp-token-cost" "mcp-token-cost" "mit" "node_modules"
      ;;
    domain-kit)
      # Same door as esim-kit: export_simple → _commit_and_push (existing sanitizer).
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths domain-kit)"
      export_simple "$sat_id" "domain-kit" "domain-operator-kit" "mit" "$extra_excludes"
      ;;
    emberline)
      echo "ERROR: emberline is a nested desk, not a top-level GitHub repo." >&2
      echo "        Parent satellite is cite-desks → alexar76/cite-desks." >&2
      echo "        Use: ./scripts/publish_all_repos.sh --satellite cite-desks" >&2
      return 1
      ;;
    tideline|solrecord|seamark|plinth)
      echo "ERROR: $sat_id is a nested desk inside alexar76/cite-desks, not its own GitHub repo." >&2
      echo "        Use: ./scripts/publish_all_repos.sh --satellite cite-desks" >&2
      return 1
      ;;
    attested-memory-hub|attested-saas-gateway)
      echo "ERROR: $sat_id moved under attested/. Use satellite id 'attested' (still GitHub-blocked)." >&2
      return 1
      ;;
    escrow-signer)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths escrow-signer)"
      export_simple "$sat_id" "escrow-signer" "escrow-signer" "mit" "$extra_excludes"
      ;;
    treasury)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths treasury)"
      export_simple "$sat_id" "treasury" "treasury" "mit" "$extra_excludes"
      ;;
    logos)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths logos)"
      export_simple "$sat_id" "logos" "logos" "mit" "$extra_excludes"
      ;;
    signal-hunt)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths signal-hunt)"
      export_simple "$sat_id" "signal-hunt" "signal-hunt" "mit" "$extra_excludes"
      ;;
    aimarket-playground)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths aimarket-playground)"
      export_simple "$sat_id" "aimarket-playground" "aimarket-playground" "mit" "$extra_excludes"
      ;;
    create-aimarket-agent)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths create-aimarket-agent)"
      export_simple "$sat_id" "create-aimarket-agent" "create-aimarket-agent" "mit" "$extra_excludes"
      ;;
    themis)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths themis)"
      export_simple "$sat_id" "themis" "themis" "mit" "$extra_excludes"
      ;;
    hestia)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths hestia)"
      export_simple "$sat_id" "hestia" "hestia" "mit" "$extra_excludes"
      ;;
    histor)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths histor)"
      export_simple "$sat_id" "histor" "histor" "mit" "$extra_excludes"
      ;;
    symmartys)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths symmartys)"
      export_simple "$sat_id" "symmartys" "symmartys" "mit" "$extra_excludes"
      ;;
    use-cases-portal)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths use-cases-portal)"
      export_simple "$sat_id" "use-cases-portal" "use-cases-portal" "mit" "$extra_excludes"
      ;;
    aimarket-mcp)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths aimarket-mcp)"
      export_simple "$sat_id" "aimarket-mcp" "aimarket-mcp" "mit" "$extra_excludes"
      ;;
    aicom)
      echo ""
      echo "━━━ aicom (trimmed factory) ━━━"
      echo "  Use scripts/publish_aicom_factory.sh for trimmed factory push."
      ;;
    hephaestus)
      local extra_excludes
      extra_excludes="$(_python_map exclude-paths hephaestus)"
      export_simple "$sat_id" "hephaestus" "hephaestus" "mit" "$extra_excludes"
      ;;
    *)
      echo "ERROR: unknown satellite: $sat_id" >&2
      echo "Run: $0 --list  to see available satellites" >&2
      return 1
      ;;
  esac
}

# Sourcing the exporter library performs no auth, remote calls or exports.
if [[ "${AICOM_MIRROR_LIBRARY_ONLY:-0}" == "1" ]]; then
  return 0
fi

# ── Main ────────────────────────────────────────────────────────────────────

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║  AI-Factory Satellite Mirror                                 ║"
echo "║  Org: ${GITHUB_ORG} / Host: ${GITHUB_HOST}                         ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""

if [[ -n "$SINGLE_SATELLITE" ]]; then
  export_satellite "$SINGLE_SATELLITE"
else
  echo "Mirroring all non-optional satellites …"
  echo ""

  errors=0
  while IFS= read -r sat_id; do
    export_satellite "$sat_id" || errors=$((errors + 1))
  done < <(_python_map list-ids)
  # The profile README (alexar76/alexar76) describes every satellite, so it goes out with every
  # full run. Until 2026-11-01 it was optional and only `mirror_satellites.sh profile` updated it,
  # and it fell behind what was published. MIRROR_SKIP_PROFILE=1 leaves it out.
  if [[ "${MIRROR_SKIP_PROFILE:-0}" != "1" ]]; then
    export_satellite profile || errors=$((errors + 1))
  fi

  echo ""
  echo "══════════════════════════════════════════════════════════════"
  if [[ $errors -eq 0 ]]; then
    echo "✅ All satellites mirrored successfully."
  else
    echo "⚠️  ${errors} satellite(s) had errors."
    exit 1
  fi
fi

echo ""
echo "Satellite URLs:"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/aimarket-desktop"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/aimarket-sdks"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/pulse-terminal"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/acex"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/ai-service-mesh"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/aimarket-hub"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/aimarket-widget"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/aimarket-protocol"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/aimarket-agent"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/aimarket-bridges"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/aimarket-plugins"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/aimarket-oracle-gateway"
  echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/aicom.wiki"
  echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/argus.wiki"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/linked-in-profile-coach"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/aicom-landing"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/alien-monitor"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/gaia"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/atlas"
echo "  https://${GITHUB_ORG}.github.io/atlas/"
echo "  https://forge.modelmarket.dev/"
echo "  https://modelmarket.dev/studio/"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/hephaestus"
echo "  https://${GITHUB_ORG}.github.io/hephaestus/"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/basanos"
echo "  https://${GITHUB_ORG}.github.io/basanos/"
echo "  https://basanos.modelmarket.dev/"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/dolos"
echo "  https://${GITHUB_ORG}.github.io/dolos/"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/logos"
echo "  https://${GITHUB_ORG}.github.io/logos/"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/signal-hunt"
echo "  https://${GITHUB_ORG}.github.io/signal-hunt/"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/aimarket-playground"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/create-aimarket-agent"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/themis"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/hestia"
echo "  https://${GITHUB_ORG}.github.io/hestia/"
echo "  https://hestia.modelmarket.dev/"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/histor"
echo "  https://${GITHUB_ORG}.github.io/histor/"
echo "  https://histor.modelmarket.dev/"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/use-cases-portal"
echo "  https://${GITHUB_ORG}.github.io/use-cases-portal/"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/oracles"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/aicom-products"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/platon"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/lottery"
echo "  https://${GITHUB_HOST}/${GITHUB_ORG}/aimarket-courses"
echo "  https://${GITHUB_ORG}.github.io/aimarket-courses/"
echo ""
echo "All repos: ./scripts/publish_all_repos.sh"
echo "Workflow:  .github/workflows/mirror-satellites.yml"
