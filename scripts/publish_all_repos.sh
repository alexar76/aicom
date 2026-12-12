#!/usr/bin/env bash
# =============================================================================
# publish_all_repos.sh — Idempotent push of satellite repos + trimmed aicom factory
#
# Source of truth: scripts/satellite-map.yaml
#
# NEVER use plain `git push origin` for aicom when satellites changed — that
# would upload satellite folders to alexar76/aicom. Use this script instead.
#
# Usage:
#   ./scripts/publish_all_repos.sh                    # all satellites + factory
#   ./scripts/publish_all_repos.sh --satellites-only  # satellites only
#   ./scripts/publish_all_repos.sh --factory-only     # trimmed aicom only
#   ./scripts/publish_all_repos.sh --satellite acex   # one satellite
#   ./scripts/publish_all_repos.sh --dry-run
#   ./scripts/publish_all_repos.sh --list
#
# Environment:
#   GH_PAT / GITHUB_TOKEN       Auth for satellite pushes
#   SATELLITE_GITHUB_ORG        Default: alexar76
#   AICOM_FACTORY_REMOTE        Override configured GitHub aicom push URL detection
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

MODE="all"
SATELLITE=""
DRY_RUN=0
NO_PUSH=0
PUSH_ONLY=0
FACTORY_ARGS=()
MIRROR_ARGS=()

usage() {
  cat <<'EOF'
publish_all_repos.sh — push satellites to their GitHub repos + trimmed aicom factory

Modes:
  (default)           Mirror all satellites, then push trimmed factory aicom
  --satellites-only   Skip factory push
  --factory-only      Push trimmed aicom only (no satellites)
  --satellite ID      Push one satellite (see --list)

Options:
  --dry-run           Preview without network writes
  --no-push           Keep local preview commits; no GitHub writes
  --push-only         Fast-forward source branches only; no GitHub API writes
  --list              List satellite ids from satellite-map.yaml
  -h, --help          This help

Examples:
  ./scripts/publish_all_repos.sh
  ./scripts/publish_all_repos.sh --satellite aimarket-hub
  ./scripts/publish_all_repos.sh --satellite aicom-wiki
  ./scripts/publish_all_repos.sh --factory-only --dry-run

Satellite ↔ monorepo map (quick reference):
  profile (optional)   ← scripts/profile-readme/README.md → alexar76/alexar76 (manual only)
  aimarket-desktop     ← desktop-integrations/ (+ language-packs migration)
  pulse-terminal       ← apps/pulse-terminal/
  acex                 ← acex/
  ai-service-mesh      ← ai-service-mesh/
  aimarket-hub         ← aimarket-hub/
  aimarket-widget      ← aimarket-widget/
  aimarket-protocol    ← aimarket-protocol/
  aimarket-agent       ← aimarket-agent/
  aimarket-sdks        ← aimarket-sdks/
  aimarket-plugins     ← plugins/ + provenance
  aimarket-oracle-gateway ← plugins/aimarket-oracle-gateway/ (Glama MCP)
  alien-monitor        ← alien-monitor/
  oracles              ← oracles/ (17 oracles + oracle-core monorepo)
  aicom-products       ← aicom-products/ (catalog shell; products/ selective)
  platon               ← platon/ (UMBRAL cave app → alexar76/platon)
  lottery              ← lottery/ (AI-Agent Oracle Lottery → alexar76/lottery)
  aimarket-courses       ← courses/ → alexar76/aimarket-courses (13 academies, Colab + Pages)
  aimarket-school        ← school/ → alexar76/aimarket-school (clip lessons + Colab)
                         · live portal: edu.modelmarket.dev (./scripts/deploy_edu_school.sh)
                         · NOT on alexar76/aicom (Gitea monorepo only + satellite)
  signal-hunt            ← signal-hunt/ → alexar76/signal-hunt (game + educational lab · hunt.modelmarket.dev)
  aimarket-playground    ← aimarket-playground/ → alexar76/aimarket-playground (guided first invoke)
  create-aimarket-agent  ← create-aimarket-agent/ → alexar76/create-aimarket-agent (scaffolding CLI)
  hestia                 ← hestia/ → alexar76/hestia (hosted runtime / hearth · :9480)
  histor                 ← histor/ → alexar76/histor (MCP tool-definition transparency log · :9490 · history: live)
  use-cases-portal       ← use-cases-portal/ → alexar76/use-cases-portal (GTM portal · use.modelmarket.dev)
  linkedin-profile-coach ← coach/ → alexar76/linked-in-profile-coach
  aicom-landing        ← aicom-landing/ → alexar76/aicom-landing
  profile (optional)   ← scripts/profile-readme/README.md → alexar76/alexar76
  aicom-wiki           ← scripts/wiki-gitea/ → alexar76/aicom.wiki
  argus-wiki           ← scripts/wiki-argus/ → alexar76/argus.wiki
  dioscuri             ← dioscuri/ → alexar76/dioscuri
  theoros              ← theoros/ → alexar76/theoros
  helios               ← helios/ → alexar76/helios
  metis                ← metis/ → alexar76/metis
  dynamis              ← dynamis/ → alexar76/dynamis (shared-GPU inference relay · Apache-2.0 · Pages landing docs/site)
  skopos               ← skopos/ → alexar76/skopos (landing → GitHub Pages)
  gaia                 ← gaia/ → alexar76/gaia (iot.modelmarket.dev · GHCR)
  atlas                ← atlas/ → alexar76/atlas (physical sensor map · Pages)
  momus                ← momus/ → alexar76/momus (runtime red team · :9400)
  basanos              ← basanos/ → alexar76/basanos (static EVM assurance)
  dolos                ← dolos/ → alexar76/dolos (dynamic EVM red team · UNI fork)

Legacy language-packs/reputation-dashboard/ is NOT a separate repo — it is
exported into aimarket-desktop at apps/reputation-dashboard/language-packs/.

Full map: scripts/satellite-map.yaml
EOF
}

list_satellites() {
  bash "$ROOT/scripts/mirror_satellites.sh" --help 2>/dev/null | head -1 || true
  # Anchored to $ROOT rather than the cwd — see the note on _python_map in
  # scripts/mirror_satellites.sh for what a relative read costs here.
  AICOM_ROOT="$ROOT" python3 - <<'PY'
import os, sys, yaml
from pathlib import Path
_map_path = Path(os.environ["AICOM_ROOT"]) / "scripts" / "satellite-map.yaml"
if not _map_path.is_file():
    sys.exit(f"satellite-map.yaml not found at {_map_path}")
m = yaml.safe_load(_map_path.read_text(encoding="utf-8"))
org = m.get("org", "alexar76")
for s in m.get("satellites", []):
    opt = " (optional)" if s.get("optional") else ""
    paths = ", ".join(str(p) for p in (s.get("paths") or []))
    print(f"  {s['id']:22} → {org}/{s['repo']}{opt}")
    print(f"    paths: {paths}")
PY
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --satellites-only) MODE="satellites"; shift ;;
    --factory-only)    MODE="factory"; shift ;;
    --satellite)       MODE="single"; SATELLITE="${2:-}"; shift 2 ;;
    --dry-run)         DRY_RUN=1; MIRROR_ARGS+=(--dry-run); FACTORY_ARGS+=(--dry-run); shift ;;
    --no-push)         NO_PUSH=1; MIRROR_ARGS+=(--no-push --keep-workdir); FACTORY_ARGS+=(--no-push); shift ;;
    --push-only)       PUSH_ONLY=1; export AICOM_MIRROR_PUSH_ONLY=1; shift ;;
    --list)            list_satellites; exit 0 ;;
    -h|--help)         usage; exit 0 ;;
    -*)                echo "unknown option: $1" >&2; usage; exit 1 ;;
    *)                 MODE="single"; SATELLITE="$1"; shift ;;
  esac
done

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║  publish_all_repos — satellite + factory publish             ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""

errors=0

mirror_one_or_all() {
  if [[ -n "$SATELLITE" ]]; then
    if ((${#MIRROR_ARGS[@]})); then
      bash "$ROOT/scripts/mirror_satellites.sh" "${MIRROR_ARGS[@]}" --satellite "$SATELLITE" || return 1
    else
      bash "$ROOT/scripts/mirror_satellites.sh" --satellite "$SATELLITE" || return 1
    fi
  elif ((${#MIRROR_ARGS[@]})); then
    bash "$ROOT/scripts/mirror_satellites.sh" "${MIRROR_ARGS[@]}" || return 1
  else
    bash "$ROOT/scripts/mirror_satellites.sh" || return 1
  fi
}

push_factory() {
  if ((${#FACTORY_ARGS[@]})); then
    bash "$ROOT/scripts/publish_aicom_factory.sh" "${FACTORY_ARGS[@]}" || return 1
  else
    bash "$ROOT/scripts/publish_aicom_factory.sh" || return 1
  fi
}

case "$MODE" in
  all)
    echo "Step 1/2: mirror satellites …"
    mirror_one_or_all || errors=$((errors + 1))
    echo ""
    echo "Step 2/2: push trimmed factory aicom …"
    push_factory || errors=$((errors + 1))
    ;;
  satellites)
    echo "Mirroring satellites only …"
    mirror_one_or_all || errors=$((errors + 1))
    ;;
  factory)
    echo "Pushing trimmed factory aicom only …"
    push_factory || errors=$((errors + 1))
    ;;
  single)
    [[ -n "$SATELLITE" ]] || { echo "error: --satellite ID required" >&2; exit 1; }
    if [[ "$SATELLITE" == "aicom" ]]; then
      echo "Satellite id 'aicom' → using publish_aicom_factory.sh"
      push_factory || errors=$((errors + 1))
    else
      echo "Mirroring satellite: $SATELLITE …"
      mirror_one_or_all || errors=$((errors + 1))
    fi
    ;;
esac

if [[ "$DRY_RUN" -eq 0 && "$NO_PUSH" -eq 0 && "$PUSH_ONLY" -eq 0 && "$MODE" == all && "$errors" -eq 0 ]]; then
  echo ""
  echo "Syncing GitHub repo descriptions and topics …"
  python3 "$ROOT/scripts/sync_github_repo_descriptions.py" || true
  python3 "$ROOT/scripts/sync_github_repo_topics.py" || true
fi

echo ""
if [[ $errors -eq 0 ]]; then
  echo "✅ publish_all_repos finished successfully (idempotent — no-op if already in sync)."
  exit 0
fi

echo "⚠️  publish_all_repos finished with $errors error(s)."
exit 1
