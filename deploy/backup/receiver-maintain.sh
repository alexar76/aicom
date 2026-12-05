#!/usr/bin/env bash
# Weekly, on the receiver, as the aicom-backup user: free the space clients' prunes released, when that is
# safe, and verify every segment's checksum (needs no client key).
#
# The trade-off of append-only: clients cannot really delete, so a compromised client's "delete everything"
# only becomes final when the receiver compacts. Until then it is undone by rolling the repository back to an
# earlier transaction (see README, "Undo a malicious prune").
#
# Since 2026-12-05 (owner: free the space of archives the planned prune already removed) compaction runs here
# automatically, guarded: the freeable bytes are read from the repository's own hints (no client key needed).
# A normal week's prune frees a small share; a share above AICOM_BACKUP_COMPACT_MAX_SHARE (default 25 %) looks
# like a mass delete, so nothing is compacted, the run says REVIEW and exits non-zero (the unit shows failed).
# After checking that the archives were removed on purpose, compact by hand:
#   sudo -u aicom-backup AICOM_BACKUP_COMPACT=1 /usr/local/sbin/aicom-backup-maintain
# AICOM_BACKUP_COMPACT=0 turns compaction off; --plan prints the decision for each repository and changes nothing.
set -uo pipefail
ROOT=/srv/aicom-backups
MODE="${AICOM_BACKUP_COMPACT:-auto}"
MAX_SHARE="${AICOM_BACKUP_COMPACT_MAX_SHARE:-25}"
PLAN=0; [[ "${1:-}" == "--plan" ]] && PLAN=1
rc=0

freeable() {  # prints "<freeable bytes> <data bytes>" from the newest hints file
  python3 - "$1" <<'PY'
import glob, os, sys, msgpack
repo = sys.argv[1]
hints = max(glob.glob(os.path.join(repo, "hints.*")), key=lambda p: int(p.rsplit(".", 1)[1]))
h = msgpack.unpackb(open(hints, "rb").read(), raw=True, strict_map_key=False)  # older hints have byte keys
compact = h.get(b"compact") or {}
total = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(os.path.join(repo, "data")) for f in fs)
print(sum(compact.values()), total)
PY
}

for repo in "$ROOT"/*/; do
  repo="${repo%/}"
  [[ -f "$repo/config" && -d "$repo/data" ]] || continue
  name="$(basename "$repo")"
  echo "== $name"
  read -r free total < <(freeable "$repo") || { echo "could not read hints: $name"; rc=1; free=0; total=0; }
  share=$(( total > 0 ? free * 100 / total : 0 ))
  echo "freeable $((free / 1048576)) MiB of $((total / 1048576)) MiB (${share} %)"
  decision=skip
  if [[ "$MODE" == "1" ]]; then decision=compact
  elif [[ "$MODE" == "auto" ]]; then
    if (( free < 1048576 )); then decision=skip
    elif (( share <= MAX_SHARE )); then decision=compact
    else decision=review
    fi
  fi
  echo "decision: $decision"
  if (( PLAN )); then continue; fi
  case "$decision" in
    compact) borg compact --lock-wait 1800 "$repo" || { echo "compact failed: $name"; rc=1; } ;;
    review)  echo "REVIEW: $name would free ${share} % (> ${MAX_SHARE} %); not compacted. Check the archives, then compact by hand."; rc=1 ;;
  esac
  borg check --repository-only --lock-wait 1800 "$repo" || { echo "CHECK FAILED: $name"; rc=1; }
  du -sh "$repo"
done
exit $rc
