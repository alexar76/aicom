#!/usr/bin/env bash
# Publish trimmed AI-Factory (aicom) tree to GitHub — WITHOUT satellite subtrees.
# Live history (append-only, PRs accepted — same as metis). Never --force / orphan.
# Reverse-import merged PRs first: ./scripts/import_factory_pr.sh
#
# Satellites (separate repos): acex, ai-service-mesh, aimarket-hub, aimarket-widget,
# aimarket-protocol, aimarket-sdks, aimarket-agent, aimarket-bridges, desktop-integrations,
# pulse-terminal, plugins, oracles, … — see scripts/satellite-map.yaml
#
# Usage:
#   ./scripts/publish_aicom_factory.sh --dry-run
#   AICOM_FACTORY_REMOTE=git@github.com:alexar76/aicom.git ./scripts/publish_aicom_factory.sh
#   ./scripts/publish_aicom_factory.sh --export-dir /tmp/aicom-factory-export
#
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

DRY_RUN=0
NO_PUSH=0
BRANCH="${AICOM_FACTORY_BRANCH:-main}"
REMOTE="${AICOM_FACTORY_REMOTE:-}"
EXPORT_DIR=""
COMMIT_MSG=""

usage() {
  cat <<'EOF'
publish_aicom_factory.sh — push factory-only aicom (exclude satellite folders)

Options:
  --dry-run              Show excludes and rsync plan only
  --no-push              Commit locally in temp clone but do not push
  --remote URL           Override AICOM_FACTORY_REMOTE / auto-detected GitHub remote
  --branch NAME          Target branch (default: main)
  --export-dir PATH      Write export to PATH instead of pushing
  --message TEXT         Commit message
  -h, --help             This help

Excluded paths are read from scripts/satellite-map.yaml (factory exclude + satellites).
Target: --remote > AICOM_FACTORY_REMOTE > configured GitHub aicom push URL.
The canonical Gitea origin is never used as a factory target or modified.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --no-push) NO_PUSH=1; shift ;;
    --remote)
      [[ $# -ge 2 && -n "$2" ]] || { echo "error: --remote requires a URL" >&2; exit 2; }
      REMOTE="$2"; shift 2 ;;
    --branch) BRANCH="${2:-}"; shift 2 ;;
    --export-dir) EXPORT_DIR="${2:-}"; shift 2 ;;
    --message) COMMIT_MSG="${2:-}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage; exit 1 ;;
  esac
done

# ── model-id gate (publish) ─────────────────────────────────────────────────
# Checks the TRACKED EXAMPLE, not this machine's config: the real
# `data/config/model_providers.yaml` is gitignored and never leaves, so the example is
# the only model config that can carry a dead id out to whoever clones this.
#
# Partial by nature and honest about it — it can only ask providers we hold a key for,
# and anything it cannot ask is reported as unverifiable and never blocks. On a laptop
# that usually means DeepSeek alone, which happens to be the example's default_provider.
# Skip provider requests when building a preview.
if [[ "$DRY_RUN" -eq 0 && "$NO_PUSH" -eq 0 && -z "$EXPORT_DIR" && -f "$ROOT/scripts/lib/common.sh" ]]; then
  # shellcheck source=scripts/lib/common.sh
  . "$ROOT/scripts/lib/common.sh"
  model_id_gate "$ROOT" "$ROOT/data/config/model_providers.example.yaml"
fi


# Resolve from local Git configuration only; discovery must never fetch or push.
# Use push URLs because a remote can fetch from GitHub but push somewhere else.
# Validate the actual host before the token rewrite below, which assumes GitHub.
_factory_target="$(python3 - "$ROOT" "$REMOTE" <<'PY'
import re
import subprocess
import sys
from urllib.parse import urlsplit

root, explicit = sys.argv[1:]


def factory_owner(url):
    if any(ord(char) <= 32 or ord(char) == 127 for char in url):
        return None
    scp = re.fullmatch(r"git@github\.com:([A-Za-z0-9][A-Za-z0-9-]*)/aicom(?:\.git)?/?", url)
    if scp:
        return scp.group(1).lower()
    try:
        parsed = urlsplit(url)
        if (parsed.scheme not in ("https", "ssh") or parsed.hostname != "github.com"
                or parsed.query or parsed.fragment):
            return None
        # Accessing port also rejects malformed netlocs such as ':not-a-port'.
        _ = parsed.port
    except ValueError:
        return None
    path = re.fullmatch(r"/([A-Za-z0-9][A-Za-z0-9-]*)/aicom(?:\.git)?/?", parsed.path)
    return path.group(1).lower() if path else None


if explicit:
    if factory_owner(explicit) is None:
        sys.exit("ERROR: factory target must be a GitHub '<org>/aicom' HTTPS or SSH URL "
                 "(--remote / AICOM_FACTORY_REMOTE).")
    selected = explicit
else:
    def git_read(*args):
        try:
            return subprocess.check_output(
                ["git", "-C", root, *args], text=True, stderr=subprocess.DEVNULL,
            ).splitlines()
        except subprocess.CalledProcessError:
            sys.exit("ERROR: cannot read configured Git remotes.")

    candidates = []
    for name in git_read("remote"):
        for url in git_read("remote", "get-url", "--push", "--all", name):
            repo = factory_owner(url)
            if repo is not None:
                candidates.append((repo, name, url))
    if not candidates:
        sys.exit("ERROR: no configured GitHub push URL for '<org>/aicom'. "
                 "Set AICOM_FACTORY_REMOTE or pass --remote URL; Gitea origin is unchanged.")
    if len({repo for repo, _, _ in candidates}) != 1:
        sys.exit("ERROR: multiple GitHub factory repositories are configured. "
                 "Select one with AICOM_FACTORY_REMOTE or --remote URL.")
    # Prefer conventional aliases, while accepting any locally configured name.
    candidates.sort(key=lambda item: (item[1] not in ("gh", "github"), item[1]))
    selected = candidates[0][2]

print(selected)
print(factory_owner(selected))
PY
)"
REMOTE="${_factory_target%$'\n'*}"
_factory_owner="${_factory_target##*$'\n'}"

TOKEN="${GH_PAT:-${GITHUB_TOKEN:-}}"
if [[ -z "$TOKEN" && "$REMOTE" =~ https://[^:/]+:([^@]+)@ ]]; then
  TOKEN="${BASH_REMATCH[1]}"
fi
if [[ -n "$TOKEN" ]]; then
  REMOTE="https://x-access-token:${TOKEN}@github.com/${_factory_owner}/aicom.git"
fi

git_auth() {
  if [[ -n "${TOKEN:-}" ]]; then
    local auth_header="AUTHORIZATION: basic $(printf 'x-access-token:%s' "$TOKEN" | base64 | tr -d '\n')"
    GIT_CONFIG_COUNT=1 \
    GIT_CONFIG_KEY_0=http.extraHeader \
    GIT_CONFIG_VALUE_0="$auth_header" \
    git "$@"
  else
    git "$@"
  fi
}

redact_remote() {
  local url="$1"
  if [[ "$url" =~ ^(https?|ssh)://[^/]+@ ]]; then
    echo "$url" | sed -E 's#^((https?|ssh)://)[^/]+@#\1***@#'
  else
    echo "$url"
  fi
}

# Factory remote excludes all of .github/ from rsync; restore public CI + community files.
# Prefer trimmed workflows under .github/workflows/factory/ (satellites absent on GitHub mirror).
copy_factory_github_assets() {
  local target="$1"
  local wf src
  mkdir -p "$target/.github/workflows"

  # Factory-specific CI / Security (required for green badges on trimmed tree).
  for pair in "ci.yml:ci.yml" "security-scan.yml:security-scan.yml" "publish-pypi.yml:publish-pypi.yml"; do
    local from="${pair%%:*}"
    local to="${pair##*:}"
    src="$ROOT/.github/workflows/factory/$from"
    if [[ ! -f "$src" ]]; then
      src="$ROOT/.github/workflows/$to"
    fi
    if [[ -f "$src" ]]; then
      cp -f "$src" "$target/.github/workflows/$to"
    fi
  done

  # Ecosystem Pages workflow is shared.
  if [[ -f "$ROOT/.github/workflows/pages-ecosystem.yml" ]]; then
    cp -f "$ROOT/.github/workflows/pages-ecosystem.yml" \
      "$target/.github/workflows/pages-ecosystem.yml"
  fi

  if [[ -d "$ROOT/.github/ISSUE_TEMPLATE" ]]; then
    mkdir -p "$target/.github/ISSUE_TEMPLATE"
    cp -R "$ROOT/.github/ISSUE_TEMPLATE/." "$target/.github/ISSUE_TEMPLATE/"
  fi
  if [[ -f "$ROOT/.github/pull_request_template.md" ]]; then
    mkdir -p "$target/.github"
    cp -f "$ROOT/.github/pull_request_template.md" "$target/.github/pull_request_template.md"
  fi
}

# .cursor/ is rsync-excluded (local IDE junk), but shared project rules must ship.
# Skip ops rules that historically re-leaked private host IPs into the public factory tree.
copy_factory_cursor_rules() {
  local target="$1"
  local skip=(metis-host-rsync.mdc green-badges.mdc)
  if [[ -d "$ROOT/.cursor/rules" ]]; then
    mkdir -p "$target/.cursor/rules"
    local f base skip_it s
    skip+=(publish-push.mdc)
    while IFS= read -r f; do
      base="$(basename "$f")"
      skip_it=0
      for s in "${skip[@]}"; do
        [[ "$base" == "$s" ]] && skip_it=1 && break
      done
      [[ "$skip_it" -eq 1 ]] && continue
      cp -f "$f" "$target/.cursor/rules/"
    done < <(find "$ROOT/.cursor/rules" -maxdepth 1 -type f -name '*.mdc')
  fi
}

# Same overlay: rsync drops .cursor, but a GitHub clone of aicom must load Cursor
# skills without a copy step. Canonical files live in agent-skills/ (Claude plugin
# pack). Whitelist only the two public skills — a new .cursor/skills dir is not
# automatically a public surface.
copy_factory_cursor_skills() {
  local target="$1"
  local src="$ROOT/agent-skills/skills"
  local name
  if [[ ! -d "$src" ]]; then
    echo "ERROR: agent-skills/skills missing — Hub MCP skills cannot ship to GitHub." >&2
    return 1
  fi
  for name in aimarket-hub-mcp warden-mcp-firewall; do
    if [[ ! -f "$src/$name/SKILL.md" ]]; then
      echo "ERROR: missing $src/$name/SKILL.md" >&2
      return 1
    fi
    mkdir -p "$target/.cursor/skills/$name"
    cp -f "$src/$name/SKILL.md" "$target/.cursor/skills/$name/SKILL.md"
  done
}

# Live-history README banner (same idea as metis in mirror_satellites.sh).
# Injected only into the GitHub clone — not committed in the monorepo README.
# Idempotent: marker short-circuits a second prepend.
_inject_factory_live_banner() {
  local target="$1"
  local readme="$target/README.md"
  local banner_marker="<!-- aicom-mirror-notice -->"
  [[ -f "$readme" ]] || return 0
  if grep -qF "$banner_marker" "$readme" 2>/dev/null; then
    return 0
  fi
  local tmp
  tmp="$(mktemp)"
  {
    printf '%s\n' "$banner_marker"
    printf '> **🔄 Synced from the canonical monorepo — live history.** `alexar76/aicom` is a\n'
    printf '> trimmed public mirror of AI-Factory (satellites live in their own repos). History\n'
    printf '> here is append-only (no force-push).\n'
    printf '> **Pull requests are welcome** — merged PRs are imported back into the monorepo\n'
    printf '> (`scripts/import_factory_pr.sh`) and re-synced here, so your contribution becomes canonical.\n'
    printf '> 💬 **[Issues](https://github.com/alexar76/aicom/issues)** · **[Pull requests](https://github.com/alexar76/aicom/pulls)** both welcome.\n'
    printf '\n'
    cat "$readme"
  } > "$tmp"
  mv "$tmp" "$readme"
  echo "LIVE banner injected into README.md"
}

# Unpublished map entries stay in the monorepo for Gitea/ops. Drop them from
# the public GitHub factory snapshot so the published map only lists live repos.
strip_unpublished_from_factory_map() {
  local tree="$1"
  python3 - "$ROOT" "$tree" <<'PY'
import sys
from pathlib import Path

root, tree = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(root / "scripts"))
from sync_knowledge_base import satellite_map_mirror_text

p = tree / "scripts" / "satellite-map.yaml"
if p.is_file():
    p.write_text(satellite_map_mirror_text(
        "scripts/satellite-map.yaml", p.read_text(), include_local_knowledge=False,
    ))
PY
}

# Fail closed on private hosts / token shapes after the trimmed tree is assembled.
run_factory_mirror_secrets() {
  local tree="$1"
  if [[ ! -x "$ROOT/scripts/verify_mirror_secrets.sh" && ! -f "$ROOT/scripts/verify_mirror_secrets.sh" ]]; then
    echo "error: scripts/verify_mirror_secrets.sh missing" >&2
    return 3
  fi
  echo "Running verify_mirror_secrets on factory tree …"
  bash "$ROOT/scripts/verify_mirror_secrets.sh" "$tree"
}

# Fail closed on records about a seller who reviews what is published about them
# (scripts/seller_review_registry.json). Until 31 December 2026 nothing checked this, and
# folders with a seller's mail and route-level results reached alexar76/aicom. A file that
# names such a seller ships only if SELLER_NAMED_PUBLIC lists it with the reason.
run_factory_seller_records() {
  local tree="$1"
  echo "Checking the factory tree for unreviewed records about registered sellers …"
  python3 "$ROOT/scripts/aicom_publish_config.py" check-seller-records "$tree"
}

# Fail closed on private correspondence (private-review.txt, mailbox dumps, seller
# private-review packs). Exclude lists drop those paths; this check refuses the publish
# if any still sit in the trimmed tree. Seller-name checks and gitleaks stay as they are.
run_factory_private_correspondence() {
  local tree="$1"
  echo "Checking the factory tree for private correspondence …"
  python3 "$ROOT/scripts/aicom_publish_config.py" check-private-correspondence "$tree"
}

EXCLUDES=()
while IFS= read -r line; do EXCLUDES+=("$line"); done < <(python3 "$ROOT/scripts/aicom_publish_config.py" list-excludes)
RSYNC_EXCLUDE_ARGS=()
while IFS= read -r line; do RSYNC_EXCLUDE_ARGS+=("$line"); done < <(python3 "$ROOT/scripts/aicom_publish_config.py" rsync-args)
# Internal colleague checklist and grant drafts (often Russian). Both forms so a
# future monorepo commit of this folder cannot be rsynced onto alexar76/aicom.
# rsync --exclude does not delete a copy already on the factory clone; the
# clone sync below removes docs/distribution and git rm drops it from the index.
DISTRIBUTION_EXCLUDES=(docs/distribution docs/distribution/)
for p in "${DISTRIBUTION_EXCLUDES[@]}"; do
  RSYNC_EXCLUDE_ARGS+=(--exclude "$p")
done

# Malware-feed study: the full write-up goes public on one date, after every feed has had its
# numbers for seven days. Until then the GitHub copy of these paths stays exactly as last
# published (the stage 1 version of 2026-10-25): the clone sync below puts the published files
# back and drops new ones, and the commit is refused if anything under them would still change.
# The date is written into HELD_UNTIL_FILE (YYYY-MM-DD, UTC); with no date there, the hold stays.
# --export-dir is a local export and is not held.
HELD_UNTIL_FILE="research/malware-feed-accuracy/publication-date.txt"
HELD_PATHS=("docs/malware-feed-accuracy*.md" "research/malware-feed-accuracy")
held_until="$(tr -d '[:space:]' < "$ROOT/$HELD_UNTIL_FILE" 2>/dev/null || true)"
HOLD_STUDY=1
if [[ "$held_until" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] && [[ ! "$(date -u +%F)" < "$held_until" ]]; then
  HOLD_STUDY=0
fi

hold_published_copy() {
  local clone="$1"; shift
  (
    cd "$clone"
    for spec in "$@"; do
      # The index still holds the GitHub tip here: rsync only touched the working tree.
      if [[ -n "$(git ls-files -- "$spec")" ]]; then
        git checkout HEAD -- "$spec"
      fi
      git clean -fdq -- "$spec"
    done
  )
}

# AIMarket School + academies are satellites only (excluded via satellite-map):
#   school/   → alexar76/aimarket-school (Colab notebooks)
#   courses/  → alexar76/aimarket-courses
# They stay in the Gitea monorepo; they must NOT ship on alexar76/aicom.

echo "== AI-Factory publish (satellite paths excluded) =="
echo "Source:  $ROOT"
echo "Remote:  $(redact_remote "${REMOTE:-<none>}")"
echo "Branch:  $BRANCH"
echo ""
echo "Excluded from factory push:"
for p in "${EXCLUDES[@]}"; do
  echo "  - $p/"
done
echo ""
echo "Education satellites (not on factory GitHub):"
echo "  − school/          → alexar76/aimarket-school"
echo "  − courses/         → alexar76/aimarket-courses"
echo ""
if [[ "$HOLD_STUDY" -eq 1 ]]; then
  echo "Kept as last published on GitHub until ${held_until:-a date is written into $HELD_UNTIL_FILE}:"
  for p in "${HELD_PATHS[@]}"; do
    echo "  = $p"
  done
  echo ""
fi

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "[dry-run] rsync args: ${RSYNC_EXCLUDE_ARGS[*]}"
  exit 0
fi

# Scan the trimmed publish tree (not the full monorepo — satellites + docs FPs).
# Paths match .github/workflows/factory/security-scan.yml.
check_repo_roots() {
  # Deny-lists leak by omission — plans/, promo/ and .momus/ reached the public mirror
  # exactly that way. Refuse to stage while any tracked root entry is unclassified.
  if ! python3 "$ROOT/scripts/aicom_publish_config.py" check-roots; then
    echo "error: refusing to publish — classify the roots above first." >&2
    return 4
  fi
}

run_factory_gitleaks() {
  local tree="$1"
  if ! command -v gitleaks >/dev/null 2>&1; then
    # No override. ALLOW_PUBLISH_WITHOUT_GITLEAKS=1 used to skip this on the promise that
    # CI's secret-scan "still gates the remote" — but CI runs AFTER the push, and a secret
    # that has been pushed to a public remote is published; a later force-push does not
    # un-publish it. The only gate that can prevent that is the one that runs before.
    echo "error: gitleaks not installed locally — refusing to publish without a pre-publish secret scan." >&2
    echo "       Install gitleaks: https://github.com/gitleaks/gitleaks (brew install gitleaks)." >&2
    return 3
  fi
  echo "Running gitleaks on trimmed factory tree …"
  local stage
  stage="$(mktemp -d)"
  for p in security web/backend web/frontend/src scripts core llm orchestrator agents; do
    if [[ -e "$tree/$p" ]]; then
      mkdir -p "$stage/$(dirname "$p")"
      cp -a "$tree/$p" "$stage/$p"
    fi
  done
  gitleaks detect --source "$stage" --redact --no-git --exit-code 1
  rm -rf "$stage"
}

WORKDIR="$(mktemp -d)"
cleanup() { rm -rf "$WORKDIR"; }
trap cleanup EXIT

TARGET="$WORKDIR/factory"
if [[ -n "$EXPORT_DIR" ]]; then
  TARGET="$EXPORT_DIR"
  mkdir -p "$TARGET"
  rsync -a --delete "${RSYNC_EXCLUDE_ARGS[@]}" "$ROOT/" "$TARGET/"
  python3 "$ROOT/scripts/aicom_publish_config.py" purge-local-excludes "$TARGET"
  for p in "${DISTRIBUTION_EXCLUDES[@]}"; do
    rm -rf "$TARGET/$p"
  done
  if [[ -e "$TARGET/docs/distribution" ]]; then
    echo "ERROR: docs/distribution reached the GitHub factory tree — refusing to export." >&2
    exit 1
  fi
  if [[ -e "$TARGET/independent" ]]; then
    echo "ERROR: independent/ reached the GitHub factory tree — refusing to export." >&2
    exit 1
  fi
  if [[ -e "$TARGET/pantheon" ]]; then
    echo "ERROR: pantheon/ reached the GitHub factory tree — refusing to export." >&2
    exit 1
  fi
  if [[ -e "$TARGET/modelmarket-blog" ]]; then
    echo "ERROR: modelmarket-blog/ reached the GitHub factory tree — refusing to export." >&2
    exit 1
  fi
  if [[ -e "$TARGET/emberline" || -e "$TARGET/cite-desks" ]]; then
    echo "ERROR: emberline/ or cite-desks/ reached the GitHub factory tree — refusing to export." >&2
    exit 1
  fi
  if [[ -e "$TARGET/pingblip" || -e "$TARGET/community-landing" ]]; then
    echo "ERROR: pingblip/ or community-landing/ reached the GitHub factory tree — refusing to export." >&2
    exit 1
  fi
  if [[ -e "$TARGET/protocol-v2-receipt-from-spec" ]]; then
    echo "ERROR: protocol-v2-receipt-from-spec/ reached the GitHub factory tree — refusing to export." >&2
    exit 1
  fi
  if [[ -e "$TARGET/protocol-v2-from-spec-rs" ]]; then
    echo "ERROR: protocol-v2-from-spec-rs/ reached the GitHub factory tree — refusing to export." >&2
    exit 1
  fi
  if [[ -e "$TARGET/protocol-v2-federator-go" ]]; then
    echo "ERROR: protocol-v2-federator-go/ reached the GitHub factory tree — refusing to export." >&2
    exit 1
  fi
  for leak in \
    attested \
    personal-attested-memory team-memory-os expert-memory-market \
    saas-compose.yml saas-edge saas-landing SAAS_PROJECTS.md \
    scripts/deploy_attested_memory.sh
  do
    if [[ -e "$TARGET/$leak" ]]; then
      echo "ERROR: attested/SaaS deploy path $leak reached the GitHub factory tree — refusing to export." >&2
      exit 1
    fi
  done
  strip_unpublished_from_factory_map "$TARGET"
  copy_factory_github_assets "$TARGET"
  copy_factory_cursor_rules "$TARGET"
  copy_factory_cursor_skills "$TARGET"
  _inject_factory_live_banner "$TARGET"
  run_factory_mirror_secrets "$TARGET"
  run_factory_seller_records "$TARGET"
  run_factory_private_correspondence "$TARGET"
  check_repo_roots
  run_factory_gitleaks "$TARGET"
  echo "OK exported factory tree → $TARGET"
  exit 0
fi

if [[ -z "$REMOTE" ]]; then
  echo "error: set --remote or AICOM_FACTORY_REMOTE or configure git origin" >&2
  exit 2
fi

echo "Cloning $(redact_remote "$REMOTE") (branch $BRANCH) …"
# Shallow tip is enough for append-only: commit on HEAD and fast-forward push
# (never --force / orphan). Full history OOMs (~1.5G+ packs) on typical laptops.
# Same pattern as scripts/mirror_satellites.sh.
git_auth clone --depth 1 --branch "$BRANCH" "$REMOTE" "$WORKDIR/clone" 2>/dev/null || {
  git_auth clone --depth 1 "$REMOTE" "$WORKDIR/clone"
  cd "$WORKDIR/clone"
  git checkout -B "$BRANCH" 2>/dev/null || git checkout -b "$BRANCH"
  cd "$ROOT"
}

CLONE="$WORKDIR/clone"

echo "Syncing factory files (deleting satellite dirs on remote) …"
rsync -a --delete "${RSYNC_EXCLUDE_ARGS[@]}" "$ROOT/" "$CLONE/"
for p in "${DISTRIBUTION_EXCLUDES[@]}"; do
  rm -rf "$CLONE/$p"
done

# Ensure satellite directories are removed even if rsync missed edge cases
for p in "${EXCLUDES[@]}"; do
  if [[ -e "$CLONE/$p" ]]; then
    rm -rf "$CLONE/$p"
  fi
done

# Runtime pipeline state must never ship to public factory remote
if [[ -e "$CLONE/data/state" ]]; then
  rm -rf "$CLONE/data/state"
fi

# rsync --exclude does not delete these from an existing remote clone
LOCAL_EXCLUDES=()
while IFS= read -r line; do LOCAL_EXCLUDES+=("$line"); done < <(python3 "$ROOT/scripts/aicom_publish_config.py" list-local-excludes)
python3 "$ROOT/scripts/aicom_publish_config.py" purge-local-excludes "$CLONE"

if [[ "$HOLD_STUDY" -eq 1 ]]; then
  hold_published_copy "$CLONE" "${HELD_PATHS[@]}"
fi

if [[ -e "$CLONE/independent" ]]; then
  echo "ERROR: independent/ reached the GitHub factory clone — refusing to push." >&2
  exit 1
fi
if [[ -e "$CLONE/pantheon" ]]; then
  echo "ERROR: pantheon/ reached the GitHub factory clone — refusing to push." >&2
  exit 1
fi
if [[ -e "$CLONE/modelmarket-blog" ]]; then
  echo "ERROR: modelmarket-blog/ reached the GitHub factory clone — refusing to push." >&2
  exit 1
fi
if [[ -e "$CLONE/emberline" || -e "$CLONE/cite-desks" ]]; then
  echo "ERROR: emberline/ or cite-desks/ reached the GitHub factory clone — refusing to push." >&2
  exit 1
fi
if [[ -e "$CLONE/pingblip" || -e "$CLONE/community-landing" ]]; then
  echo "ERROR: pingblip/ or community-landing/ reached the GitHub factory clone — refusing to push." >&2
  exit 1
fi
if [[ -e "$CLONE/protocol-v2-receipt-from-spec" ]]; then
  echo "ERROR: protocol-v2-receipt-from-spec/ reached the GitHub factory clone — refusing to push." >&2
  exit 1
fi
if [[ -e "$CLONE/protocol-v2-from-spec-rs" ]]; then
  echo "ERROR: protocol-v2-from-spec-rs/ reached the GitHub factory clone — refusing to push." >&2
  exit 1
fi
if [[ -e "$CLONE/protocol-v2-federator-go" ]]; then
  echo "ERROR: protocol-v2-federator-go/ reached the GitHub factory clone — refusing to push." >&2
  exit 1
fi
for leak in \
  attested \
  personal-attested-memory team-memory-os expert-memory-market \
  saas-compose.yml saas-edge saas-landing SAAS_PROJECTS.md \
  scripts/deploy_attested_memory.sh
do
  if [[ -e "$CLONE/$leak" ]]; then
    echo "ERROR: attested/SaaS deploy path $leak reached the GitHub factory clone — refusing to push." >&2
    exit 1
  fi
done

strip_unpublished_from_factory_map "$CLONE"

cd "$CLONE"
git add -A

# Force-remove excluded paths from git index
for p in "${EXCLUDES[@]}"; do
  git rm -rf --ignore-unmatch "$p" 2>/dev/null || true
done
for p in "${LOCAL_EXCLUDES[@]}"; do
  git rm -rf --ignore-unmatch "$p" 2>/dev/null || true
done
# artifacts/* is a git-rm glob. Restore the public keep-list after that pass.
while IFS= read -r keep; do
  [[ -n "$keep" ]] || continue
  if [[ -e "$ROOT/$keep" ]]; then
    mkdir -p "$(dirname "$keep")"
    rsync -a "$ROOT/$keep" "$(dirname "$keep")/"
    git add -- "$keep"
  fi
done < <(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); from aicom_publish_config import FACTORY_ARTIFACT_KEEP; print("\n".join(FACTORY_ARTIFACT_KEEP))' "$ROOT/scripts")
if [[ -f "$ROOT/artifacts/kaggle-histor/notebook.ipynb" && ! -f artifacts/kaggle-histor/notebook.ipynb ]]; then
  echo "ERROR: public kaggle-histor notebook missing from factory clone — refusing to push." >&2
  exit 1
fi
for p in "${DISTRIBUTION_EXCLUDES[@]}"; do
  git rm -rf --ignore-unmatch "$p" 2>/dev/null || true
done
git rm -rf --ignore-unmatch data/state 2>/dev/null || true
if [[ -e docs/distribution ]]; then
  echo "ERROR: docs/distribution reached the GitHub factory clone — refusing to push." >&2
  exit 1
fi

copy_factory_github_assets "$CLONE"
copy_factory_cursor_rules "$CLONE"
copy_factory_cursor_skills "$CLONE"
_inject_factory_live_banner "$CLONE"
run_factory_mirror_secrets "$CLONE"
run_factory_seller_records "$CLONE"
run_factory_private_correspondence "$CLONE"
check_repo_roots
run_factory_gitleaks "$CLONE"
git add -A
for wf in pages-ecosystem.yml ci.yml security-scan.yml; do
  [[ -f "$CLONE/.github/workflows/$wf" ]] && git add ".github/workflows/$wf"
done
[[ -d "$CLONE/.github/ISSUE_TEMPLATE" ]] && git add ".github/ISSUE_TEMPLATE/"
[[ -f "$CLONE/.github/pull_request_template.md" ]] && git add ".github/pull_request_template.md"
[[ -f "$CLONE/README.md" ]] && git add "README.md"

# Certify the staged objects too, after every filter and explicit add has run.
bash "$ROOT/scripts/verify_mirror_secrets.sh" "$CLONE" --git-index

if [[ "$HOLD_STUDY" -eq 1 ]] && ! git diff --cached --quiet HEAD -- "${HELD_PATHS[@]}"; then
  echo "ERROR: held study paths would change on GitHub before ${held_until:-their publication date} — refusing to push:" >&2
  git diff --cached --name-status HEAD -- "${HELD_PATHS[@]}" >&2
  exit 1
fi

if [[ -n "${AICOM_MIRROR_EXPECTED_PARENT:-}" || -n "${AICOM_MIRROR_EXPECTED_TREE:-}" ]]; then
  if [[ "${AICOM_MIRROR_PUSH_ONLY:-0}" -ne 1 || "$(git rev-parse HEAD)" != "${AICOM_MIRROR_EXPECTED_PARENT:-}" \
      || "$(git write-tree)" != "${AICOM_MIRROR_EXPECTED_TREE:-}" ]]; then
    echo "ERROR: factory branch or export changed since review. Nothing pushed." >&2
    exit 1
  fi
fi

# ── Divergence guard (live mode, same as metis) ───────────────────────────
# Outbound sync leaves a "chore(factory): sync …" commit at the tip.
# The previous snapshot-era tip is also allowed so the first live publish
# can append on top of the last orphan commit (forks then share ancestry).
# If the tip is anything else, a PR was merged — refuse rather than revert it.
head_subj="$(git log -1 --format=%s 2>/dev/null || true)"
case "$head_subj" in
  "chore(factory): sync"* | "aicom — AI-Factory monorepo (public mirror, single-commit snapshot)"* | "")
    : ;;
  *)
    if [[ "${ALLOW_DIVERGENCE:-0}" != "1" ]]; then
      echo "ERROR: factory tip is NOT a monorepo-sync commit — a PR was likely merged:" >&2
      echo "         \"$head_subj\"" >&2
      echo "  Refusing to sync (an overwrite would revert it). Import it first:" >&2
      echo "         ./scripts/import_factory_pr.sh" >&2
      echo "  …review + commit into the monorepo, then re-run with ALLOW_DIVERGENCE=1." >&2
      exit 1
    fi
    echo "WARNING: proceeding over external tip (ALLOW_DIVERGENCE=1): \"$head_subj\""
    ;;
esac

if git diff --cached --quiet && git diff --quiet; then
  echo "Nothing to commit — factory remote already matches trimmed tree."
  exit 0
fi

MSG="${COMMIT_MSG:-}"
if [[ -z "$MSG" ]]; then
  MSG="chore(factory): sync from monorepo"
elif [[ "$MSG" != "chore(factory): sync"* ]]; then
  MSG="chore(factory): sync from monorepo"$'\n\n'"$MSG"
fi

# Credit curated human contributors on the sync commit (scripts/aicom-coauthors.txt).
# Live history also keeps merged PR authors in git log; this list is extra credit
# so humans already landed via the old snapshot still appear on sync commits.
COAUTHORS_FILE="${ROOT}/scripts/aicom-coauthors.txt"
if [[ -f "$COAUTHORS_FILE" ]]; then
  _coauthor_block=""
  while IFS= read -r _ca; do
    _ca="${_ca%%#*}"                       # drop trailing/inline comments
    _ca="${_ca#"${_ca%%[![:space:]]*}"}"   # ltrim
    _ca="${_ca%"${_ca##*[![:space:]]}"}"   # rtrim
    [[ -z "$_ca" ]] && continue
    _coauthor_block+="Co-authored-by: ${_ca}"$'\n'
  done < "$COAUTHORS_FILE"
  if [[ -n "$_coauthor_block" ]]; then
    MSG="${MSG}"$'\n\n'"${_coauthor_block%$'\n'}"
    echo "Crediting co-authors from $(basename "$COAUTHORS_FILE"):"
    printf '%s\n' "$_coauthor_block" | sed 's/^/  /'
  fi
fi

# Same strip as school + every satellite mirror: drop AI/CI Co-authored-by /
# Signed-off-by tooling trailers; keep humans from aicom-coauthors.txt.
MSG="$(printf '%s\n' "$MSG" | python3 "$ROOT/scripts/sanitize_git_commit_meta.py")"

# LIVE mode — commit ON TOP of existing GitHub history. Never orphan, never --force.
# (The previous snapshot path dropped .git and force-pushed; that broke contributor
# forks — GitHub then refused PRs as unrelated histories.)
GIT_AUTHOR_NAME="${AICOM_MIRROR_GIT_AUTHOR_NAME:-Aleksandr Artamokhov}"
GIT_AUTHOR_EMAIL="${AICOM_MIRROR_GIT_AUTHOR_EMAIL:-86793359+alexar76@users.noreply.github.com}"
python3 "$ROOT/scripts/sanitize_git_commit_meta.py" --check-author "$GIT_AUTHOR_NAME" "$GIT_AUTHOR_EMAIL"
git -c user.name="$GIT_AUTHOR_NAME" -c user.email="$GIT_AUTHOR_EMAIL" \
  commit --author="$GIT_AUTHOR_NAME <$GIT_AUTHOR_EMAIL>" -m "$MSG"

if [[ "$NO_PUSH" -eq 1 ]]; then
  echo "OK committed (live, append-only) in $CLONE (not pushed)"
  echo "Review: cd $CLONE && git log -1 --stat"
  trap - EXIT
  echo "Temp clone kept at $CLONE (not deleted due to --no-push)"
  exit 0
fi

echo "Pushing (append-only, no --force) to $(redact_remote "$REMOTE") ($BRANCH) …"
git_auth push "$REMOTE" "HEAD:$BRANCH" || {
  echo "ERROR: push rejected (non-fast-forward means the remote advanced —" >&2
  echo "       likely a just-merged PR). Do NOT --force. Reverse-import, then retry:" >&2
  echo "         ./scripts/import_factory_pr.sh" >&2
  exit 1
}
echo "OK factory remote updated (live history, satellites excluded)"
