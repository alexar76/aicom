#!/usr/bin/env bash
# Dump open Dependabot + Code Scanning alerts for every alexar76-owned repo.
#
# Writes workspace-root file `dep_errors_all` (same section style as `dep_errors`):
#   === dependabot <repo> ===
#   [ ... JSON array, paginated ... ]
#   === code-scanning <repo> ===
#   [ ... JSON array, paginated ... ]
#
# Auth (alexar76):
#   export GH_PAT='ghp_…'   # needs security_events (or repo) + public_repo / repo
#   # or: export GITHUB_TOKEN=…
#
# Usage:
#   ./scripts/dump_github_security_alerts.sh
#   ./scripts/dump_github_security_alerts.sh --owner alexar76 --out dep_errors_all
#   ./scripts/dump_github_security_alerts.sh --repo aicom   # single repo (like dep_errors)
#
# Do not commit dep_errors / dep_errors_all (gitignored).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

OWNER="alexar76"
OUT="dep_errors_all"
ERR_LOG="dep_errors_all.err"
ONLY_REPO=""
API="https://api.github.com"
PER_PAGE=100

usage() {
  sed -n '2,22p' "$0" | sed 's/^# \{0,1\}//'
  exit "${1:-0}"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help) usage 0 ;;
    --owner) OWNER="${2:?}"; shift 2 ;;
    --out) OUT="${2:?}"; shift 2 ;;
    --repo) ONLY_REPO="${2:?}"; shift 2 ;;
    *) echo "Unknown arg: $1" >&2; usage 1 ;;
  esac
done

TOKEN="${GH_PAT:-${GITHUB_TOKEN:-}}"
if [[ -z "$TOKEN" ]]; then
  echo "Set GH_PAT (preferred) or GITHUB_TOKEN for alexar76." >&2
  exit 1
fi

auth_hdr=(-H "Authorization: Bearer ${TOKEN}" -H "Accept: application/vnd.github+json" -H "X-GitHub-Api-Version: 2022-11-28")

probe="$(curl -sS -o /tmp/gh_sec_probe.json -w '%{http_code}' "${auth_hdr[@]}" "${API}/user" || true)"
if [[ "$probe" != "200" ]]; then
  echo "GitHub auth failed (HTTP ${probe}). Refresh GH_PAT for alexar76 (security_events + repo)." >&2
  head -c 400 /tmp/gh_sec_probe.json 2>/dev/null || true
  echo >&2
  exit 1
fi
login="$(python3 -c 'import json; print(json.load(open("/tmp/gh_sec_probe.json")).get("login",""))')"
echo "Authenticated as: ${login} (expect alexar76)"

# Paginate a GitHub list endpoint → stdout as one JSON array.
# On 404/403 (feature off / no access) writes [] and logs to ERR_LOG.
fetch_alerts() {
  local url="$1"
  local label="$2"
  local tmp
  tmp="$(mktemp)"
  local page_url="$url"
  local code
  : >"$tmp"
  while [[ -n "$page_url" ]]; do
    local headers body
    headers="$(mktemp)"
    body="$(mktemp)"
    code="$(curl -sS -D "$headers" -o "$body" -w '%{http_code}' "${auth_hdr[@]}" "$page_url" || echo 000)"
    if [[ "$code" != "200" ]]; then
      echo "${label}: HTTP ${code}" >>"$ERR_LOG"
      head -c 300 "$body" >>"$ERR_LOG" 2>/dev/null || true
      echo >>"$ERR_LOG"
      rm -f "$headers" "$body"
      # empty array for this section so parsers stay uniform
      if [[ ! -s "$tmp" ]]; then
        echo '[]'
      else
        python3 - "$tmp" <<'PY'
import json,sys
chunks=[]
for line in open(sys.argv[1]):
    line=line.strip()
    if not line: continue
    chunks.append(json.loads(line))
flat=[]
for c in chunks:
    if isinstance(c, list): flat.extend(c)
    else: flat.append(c)
print(json.dumps(flat))
PY
      fi
      rm -f "$tmp"
      return 0
    fi
    # one JSON array per page → append as a line for later merge
    python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert isinstance(d,list); print(json.dumps(d))' "$body" >>"$tmp"
    # Link: <url>; rel="next"
    page_url="$(python3 - "$headers" <<'PY'
import re,sys
text=open(sys.argv[1],encoding='utf-8',errors='replace').read()
m=re.search(r'(?im)^link:\s*(.+)$', text)
if not m:
    print("")
    raise SystemExit
parts=m.group(1).split(",")
for p in parts:
    if 'rel="next"' in p:
        u=re.search(r'<([^>]+)>', p)
        if u:
            print(u.group(1))
            raise SystemExit
print("")
PY
)"
    rm -f "$headers" "$body"
  done
  python3 - "$tmp" <<'PY'
import json,sys
flat=[]
for line in open(sys.argv[1]):
    line=line.strip()
    if not line: continue
    chunk=json.loads(line)
    if isinstance(chunk, list):
        flat.extend(chunk)
    else:
        flat.append(chunk)
print(json.dumps(flat))
PY
  rm -f "$tmp"
}

list_repos() {
  if [[ -n "$ONLY_REPO" ]]; then
    echo "$ONLY_REPO"
    return 0
  fi
  local page=1
  local names=()
  while true; do
    local body code
    body="$(mktemp)"
    code="$(curl -sS -o "$body" -w '%{http_code}' "${auth_hdr[@]}" \
      "${API}/user/repos?per_page=${PER_PAGE}&page=${page}&affiliation=owner&sort=full_name")"
    if [[ "$code" != "200" ]]; then
      echo "Failed listing repos (HTTP ${code})" >&2
      cat "$body" >&2
      rm -f "$body"
      exit 1
    fi
    local batch count
    batch="$(python3 - "$body" "$OWNER" <<'PY'
import json,sys
owner=sys.argv[2]
for r in json.load(open(sys.argv[1])):
    if r.get("owner",{}).get("login")==owner and not r.get("fork"):
        # include public + private owned non-forks; alerts need auth either way
        print(r["name"])
PY
)"
    count="$(printf '%s\n' "$batch" | grep -c . || true)"
    if [[ "$count" -eq 0 ]]; then
      rm -f "$body"
      break
    fi
    while IFS= read -r n; do
      [[ -n "$n" ]] && names+=("$n")
    done <<<"$batch"
    rm -f "$body"
    if [[ "$count" -lt "$PER_PAGE" ]]; then
      break
    fi
    page=$((page + 1))
  done
  printf '%s\n' "${names[@]}"
}

: >"$ERR_LOG"
: >"$OUT"

REPOS=()
while IFS= read -r _repo; do
  [[ -n "$_repo" ]] && REPOS+=("$_repo")
done < <(list_repos)
echo "Repos: ${#REPOS[@]} (owner=${OWNER}) → ${OUT}"

for r in "${REPOS[@]}"; do
  echo "── ${r}"
  {
    echo "=== dependabot ${r} ==="
    fetch_alerts \
      "${API}/repos/${OWNER}/${r}/dependabot/alerts?state=open&per_page=${PER_PAGE}" \
      "dependabot ${r}"
    echo
    echo "=== code-scanning ${r} ==="
    fetch_alerts \
      "${API}/repos/${OWNER}/${r}/code-scanning/alerts?state=open&per_page=${PER_PAGE}" \
      "code-scanning ${r}"
    echo
  } >>"$OUT"
done

python3 - "$OUT" <<'PY'
import json,re,sys
from collections import Counter
text=open(sys.argv[1],encoding='utf-8').read()
parts=re.split(r'^=== (dependabot|code-scanning) (\S+) ===\s*$', text, flags=re.M)
i=1
rows=[]
while i+2 < len(parts):
    kind,repo,body=parts[i],parts[i+1],parts[i+2].strip()
    try:
        data=json.loads(body) if body else []
    except Exception:
        data=[]
    n=len(data) if isinstance(data,list) else 0
    sev=Counter()
    if isinstance(data,list):
        for a in data:
            if kind=='dependabot':
                s=(a.get('security_advisory') or {}).get('severity') or '?'
            else:
                rule=a.get('rule') or {}
                s=rule.get('security_severity_level') or rule.get('severity') or a.get('severity') or '?'
            sev[s]+=1
    rows.append((repo, kind, n, dict(sev)))
    i+=3
print("--- summary ---")
by_repo={}
for repo,kind,n,sev in rows:
    by_repo.setdefault(repo,{})[kind]=(n,sev)
nonzero=0
for repo in sorted(by_repo):
    d=by_repo[repo]
    dn,ds=d.get('dependabot',(0,{}))
    cn,cs=d.get('code-scanning',(0,{}))
    if dn or cn:
        nonzero+=1
        print(f"{repo}: dependabot={dn} {ds}; code-scanning={cn} {cs}")
print(f"repos_with_open_alerts={nonzero} / {len(by_repo)}")
PY

echo "Wrote ${OUT} ($(wc -c <"$OUT" | tr -d ' ') bytes). Errors (if any): ${ERR_LOG}"
