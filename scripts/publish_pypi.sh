#!/usr/bin/env bash
# Publish a Python package from the monorepo (or satellite path) to PyPI.
#
# Usage:
#   PYPI_API_TOKEN=pypi-xxx ./scripts/publish_pypi.sh aimarket-agent
#   ./scripts/publish_pypi.sh aimarket-agent --dry-run
#   ./scripts/publish_pypi.sh aimarket-agent --testpypi
#
# Requires: any installed Python 3.11+ (uv, Homebrew or python.org); the script builds in its own venv.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PKG="${1:-}"
DRY_RUN=0
VERBOSE=0
TEST_PYPI=0

# Monorepo path when the PyPI project name differs from the folder (gaia/ → aimarket-gaia-gateway).
resolve_package_dir() {
  local arg="$1"
  if [[ -f "$ROOT/$arg/pyproject.toml" ]]; then
    PKG="$arg"
    return 0
  fi
  case "$arg" in
    aimarket-gaia-gateway|gaia-gateway) PKG="gaia"; return 0 ;;
    # The only tree. A plugins/aimarket-provenance/ re-export shim (1.1.0, no code) also
    # declared this name until 2026-10-15; it is gone, and the aimarket-plugins mirror
    # builds its plugins/aimarket-provenance/ from here. Named so it never depends on find.
    aimarket-provenance) PKG="aimarket-hub/plugins/aimarket-provenance"; return 0 ;;
  esac
  # Every match, then refuse ambiguity — never "the first one find happened to hand back".
  #
  # `.claude/worktrees/` holds full copies of this monorepo at whatever commit a session
  # was working on, and `find` walks them: `.claude` sorts before `platon`, so asking to
  # publish aimarket-platon resolved to a week-old worktree copy and built 0.1.0 out of
  # the ORACLES tree, which in that snapshot still carried the pre-rename name. It got as
  # far as a finished wheel and was stopped by the secret gate, for an unrelated reason.
  # That is luck, not a control. Worktrees are excluded, and if two live trees ever claim
  # one name the script says so instead of guessing — that collision is a real
  # pre-publication blocker (see verify_published_dist_freshness.py).
  #
  # The excluded directories are pruned by NAME, which find tests only on what it finds
  # below $ROOT. A `-not -path '*/.claude/*'` test saw the whole path instead, and an agent
  # session's checkout is itself under .claude/worktrees/<name>/, so there it excluded
  # every package and only the aliases above resolved. Pruning also stops find walking
  # the worktree copies at all. The root artifacts/ tree contains release-source
  # snapshots and uv sdist caches with the SAME project metadata as live packages;
  # those are evidence/build inputs, never additional first-party source projects.
  # Match that tree against this ROOT exactly so an artifacts/ ancestor outside
  # the checkout cannot hide every package, either.
  #
  # `.tmp*/` is ignored by git and holds whatever a session put aside. On 2026-11-28 an audit
  # unpacked every mirror under .tmp/audit-20261128/sources/, and the next
  # `publish_pypi.sh aimarket-histor` stopped on "declared by 2 pyproject.toml files": the
  # unpacked mirror copy and histor/. Refusing was right; such a copy is not a second source
  # project, so it is pruned like the worktree copies.
  #
  # On 2026-12-27 it was Kilo's worktree: .kilo/worktrees/goldenrod-freckle stopped aimarket-tee
  # the same way. Naming each tool's folder never ends, so a match inside another checkout (a
  # folder below $ROOT with a .git of its own: a worktree, a clone, an unpacked mirror) is
  # skipped wherever it lies. .kilo is still pruned by name, so find does not walk it.
  local f name dir up
  local -a matches=()
  while IFS= read -r -d '' f; do
    name="$(grep -E '^name = ' "$f" | head -1 | sed -E 's/^name = "([^"]+)".*/\1/')"
    if [[ "$name" == "$arg" ]]; then
      dir="${f%/pyproject.toml}"
      up="$dir"
      while [[ "$up" != "$ROOT" && ! -e "$up/.git" ]]; do up="${up%/*}"; done
      [[ "$up" == "$ROOT" ]] || continue
      matches+=("${dir#"$ROOT"/}")
    fi
  done < <(
    find "$ROOT" -mindepth 1 \
      \( -path "$ROOT/artifacts" -o -name .git -o -name .venv -o -name venv \
         -o -name node_modules -o -name .claude -o -name .kilo -o -name .upstreams -o -name site-packages \
         -o -name .cache -o -name uv-cache -o -name build -o -name dist \
         -o -name '.tmp*' \) -prune -o \
      -name pyproject.toml \
      -not -path '*/create-aimarket-agent/src/*' \
      -print0
  )
  if [[ ${#matches[@]} -eq 1 ]]; then
    PKG="${matches[0]}"
    return 0
  fi
  if [[ ${#matches[@]} -gt 1 ]]; then
    echo "error: '$arg' is declared by ${#matches[@]} pyproject.toml files:" >&2
    printf '  %s/pyproject.toml\n' "${matches[@]}" >&2
    echo "Pass the directory explicitly, or give one of them a different name." >&2
    exit 2
  fi
  return 1
}

usage() {
  cat <<'EOF'
publish_pypi.sh — build and upload a package to PyPI

  PYPI_API_TOKEN=pypi-... ./scripts/publish_pypi.sh <package-dir-or-pypi-name>

  <package-dir-or-pypi-name>  Monorepo path (e.g. aimarket-hub, gaia) or PyPI name
                              (e.g. aimarket-gaia-gateway → gaia/,
                               aimarket-provenance → aimarket-hub/plugins/aimarket-provenance/)

Options:
  --dry-run     Build + twine check only
  --verbose     Pass --verbose to twine upload (PyPI's reason for a 400 is only printed then)
  --testpypi    Upload to https://test.pypi.org (token from TESTPYPI_API_TOKEN)
  -h, --help    This help

First-time setup:
  1. Create account: https://pypi.org/account/register/
  2. Enable 2FA (required for new projects)
  3. Create API token: https://pypi.org/manage/account/token/
     Scope: "Entire account" (first upload) or project aimarket-agent
  4. export PYPI_API_TOKEN=pypi-...
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --verbose) VERBOSE=1; shift ;;
    --testpypi) TEST_PYPI=1; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "unknown option: $1" >&2; usage; exit 1 ;;
    *) PKG="$1"; shift ;;
  esac
done

[[ -n "$PKG" ]] || { usage; exit 1; }
PKG_ARG="$PKG"
if ! resolve_package_dir "$PKG"; then
  echo "error: no pyproject.toml for package '$PKG_ARG' (path or PyPI project name)" >&2
  exit 2
fi
[[ -f "$ROOT/$PKG/pyproject.toml" ]] || {
  echo "error: no pyproject.toml at $ROOT/$PKG/" >&2
  exit 2
}
if [[ "$PKG" != "$PKG_ARG" ]]; then
  echo "Resolved '$PKG_ARG' → monorepo path $PKG/"
fi

# ── Trusted Publishing only ───────────────────────────────────────────────
# These projects are published by their mirror's GitHub workflow from a version tag, with PEP 740
# attestations (PyPI records which repository, tag and workflow built the files). An upload from here
# carries none, and the version can never get one afterwards: a PyPI file cannot be replaced.
# On 2026-12-31 aimarket-histor 0.14.38 went up from this script with an account token while §266 was
# about to tag it; the bytes equalled main, but the release lost its attestation and PyPI mailed a
# warning. --dry-run (build and checks only) and --testpypi stay allowed.
TRUSTED_PUBLISHING_ONLY=(aimarket-histor)
project_name="$(sed -nE 's/^name *= *"([^"]+)".*/\1/p' "$ROOT/$PKG/pyproject.toml" | head -1)"
for trusted in "${TRUSTED_PUBLISHING_ONLY[@]}"; do
  if [[ "$project_name" == "$trusted" && $DRY_RUN -eq 0 && $TEST_PYPI -eq 0 ]]; then
    echo "error: $project_name is published only by Trusted Publishing, never from here." >&2
    echo "Release it with the tag: scripts/check_release_mirror.py, then scripts/tag_satellite_release.sh" >&2
    echo "vX.Y.Z <mirror>; the mirror's 'Publish PyPI' workflow builds and uploads it. Nothing uploaded." >&2
    exit 3
  fi
done

# ── Build Python ──────────────────────────────────────────────────────────────
# macOS's `python3` is Xcode's 3.9, and almost every package here needs 3.11+: aimarket-hub's
# setup.py runs ui_assets.py, whose `str | Path | None` annotations 3.9 cannot evaluate, so the
# build died before it started (2026-11-01). The build therefore runs in a venv of an installed
# Python that meets the package's requires-python floor (3.11 at least), kept between runs.
# PUBLISH_PYTHON=/path/to/python picks the interpreter explicitly.
floor="$(sed -nE 's/^requires-python *= *"[^0-9]*3\.([0-9]+).*/\1/p' "$ROOT/$PKG/pyproject.toml" | head -1)"
(( ${floor:-0} >= 11 )) || floor=11
pick_python() {
  local c v
  local -a candidates=()
  # 3.12 first (the 3.17.0 hub release was built with it), the newest last; uv keeps its
  # interpreters off PATH, so its folder is searched too.
  for v in 12 13 11 14; do
    candidates+=(python3.$v "$HOME"/.local/share/uv/python/cpython-3.$v*/bin/python3.$v
                 /opt/homebrew/bin/python3.$v /usr/local/bin/python3.$v)
  done
  candidates+=(python3)
  [[ -n "${PUBLISH_PYTHON:-}" ]] && candidates=("$PUBLISH_PYTHON")
  for c in "${candidates[@]}"; do
    command -v "$c" >/dev/null 2>&1 || continue
    if "$c" -c "import sys; sys.exit(sys.version_info < (3, $floor))" 2>/dev/null; then
      command -v "$c"
      return 0
    fi
  done
  return 1
}
if ! base_python="$(pick_python)"; then
  echo "error: $PKG needs Python 3.$floor or newer and none was found (python3 here is $(python3 -V 2>&1))." >&2
  echo "Install one (uv python install 3.12, or brew install python@3.12) or set PUBLISH_PYTHON." >&2
  exit 2
fi
venv="${XDG_CACHE_HOME:-$HOME/.cache}/aicom-publish/venv-$("$base_python" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
[[ -x "$venv/bin/python" ]] || "$base_python" -m venv "$venv"
PY="$venv/bin/python"
echo "== Build Python: $("$PY" -V 2>&1) ($venv) =="
# cryptography: the secret gate below needs it to tell a private key from other binary-looking text. Without the
# repository's own .venv (a clean worktree) the gate runs in this venv and stopped aimarket-symmartys on 2026-12-27.
"$PY" -m pip install --quiet --upgrade pip build twine cryptography

# ── Freshness gate ────────────────────────────────────────────────────────────
# Is the version about to be published actually a NEW version? A distribution whose
# tree moved on while its version string stayed put is worse than an unpublished one:
# `pip install <name>==<same version>` serves the older codebase, so every fix in the
# tree is unreachable. Nineteen distributions were in that state at once; the guard
# that detects it was written afterwards and then wired to nothing, so it happened
# again — aimarket-platon 0.1.1 sat on PyPI for eleven days without the
# X-Forwarded-For fix that its own tree had, and nobody was told.
#
# Scoped to this package's own tree so it costs one PyPI fetch, not ninety.
# Override for a deliberate re-upload of identical bytes: SKIP_FRESHNESS_GATE=1.
if [[ "${SKIP_FRESHNESS_GATE:-0}" != "1" ]]; then
  _tree="${PKG%%/*}"
  echo "== Freshness gate ($_tree) =="
  if ! "$PY" "$ROOT/scripts/verify_published_dist_freshness.py" "$_tree"; then
    echo "" >&2
    # The gate checks the whole $_tree tree, so the DIVERGED distribution can be another one in it
    # (2026-10-28: publishing aimarket-hub 3.16.1 stopped on aimarket-provenance 2.3.0, and the old
    # text told the publisher to bump the hub, which was already ahead).
    echo "refusing to publish: a distribution in the $_tree tree (marked DIVERGED above) is on PyPI" >&2
    echo "at its current version with different bytes. Bump 'version' in THAT distribution's" >&2
    echo "pyproject.toml (and a plugin class version that must match), not necessarily $PKG's." >&2
    echo "SKIP_FRESHNESS_GATE=1 only for a deliberate re-upload of identical bytes." >&2
    exit 1
  fi
fi

echo "== Build $PKG =="
cd "$ROOT/$PKG"
rm -rf dist build *.egg-info
"$PY" -m build
"$PY" -m twine check --strict dist/*

# PyPI refuses any file whose metadata carries `Private :: Do Not Upload` with a bare
# "400 Bad Request" at upload time — after the dry run has said OK. Said here instead, by
# name, so the dry run is the one that fails (aimarket-hestia, 2026-10-14).
for wheel in dist/*.whl; do
  if "$PY" -m zipfile -l "$wheel" >/dev/null 2>&1 && \
     unzip -p "$wheel" '*.dist-info/METADATA' 2>/dev/null | grep -q '^Classifier: Private :: Do Not Upload'; then
    echo "ERROR $PKG is marked 'Private :: Do Not Upload' in pyproject.toml classifiers;" >&2
    echo "      PyPI rejects it. Remove that classifier only if this package is meant to be public." >&2
    exit 1
  fi
done

# ── Secret gate ───────────────────────────────────────────────────────────────
# Runs on every build, including --dry-run, and BEFORE any upload. A PyPI version can be
# yanked but never replaced or truly withdrawn, so a secret published here is published
# permanently — the artifact stays downloadable from the yanked release.
#
# This is not hypothetical. hatchling, given no explicit sdist file set, walks UP the tree for
# a .gitignore and uses it as its exclusion list. Inside the monorepo it finds one whose
# `**/data/` rule hides key material; build the same package where that ancestor is not
# reachable — a CI checkout of one subdirectory, a Docker build context, an rsync'd release
# dir — and the rule disappears with it. Reproduced 2026-07-30: an out-of-tree sdist build of
# oracles/oracles/chronos packaged data/chronos_signing_key, an Ed25519 PRIVATE key, in
# plaintext. Whoever holds an oracle's signing key can forge its receipts, which is the entire
# trust story of this ecosystem.
#
# Only oracles/core and aimarket-bridges declare allow-lists today; 17 oracles, both platon
# trees and gaia do not. (An earlier version of this comment claimed they all did — they never
# did, and a comment asserting a protection that is absent is worse than no comment.) So this
# gate is not a backstop for a solved problem, it is the only thing standing in front of most of
# these packages.
#
# It also refuses PATH TRAVERSAL, which is not a secret-leak problem but belongs to the same
# family: something outside the package escaping into the artifact. `aimarket-platon 0.1.0` is
# live on PyPI right now carrying `aimarket_platon-0.1.0/../README.md`, and pip refuses to
# install that sdist outright — "would be extracted to ... which is outside the destination".
# The first version of this gate passed it, because it only looked for secrets by name. A member
# that escapes its own root is malformed by construction and can never be right.
echo "== Secret gate =="
gate_hits=""
for archive in dist/*.tar.gz dist/*.whl; do
  [[ -e "$archive" ]] || continue
  secret_python="$ROOT/.venv/bin/python"
  [[ -x "$secret_python" ]] || secret_python="$PY"
  if ! "$secret_python" -I "$ROOT/scripts/verify_distribution_secrets.py" "$archive"; then
    echo "error: distribution contents failed the secret gate — nothing uploaded" >&2
    exit 4
  fi
  if [[ "$archive" == *.tar.gz ]]; then
    listing="$(tar -tzf "$archive")"
  else
    listing="$(unzip -Z1 "$archive")"
  fi
  # Paths that must never be inside a distribution. `data/` covers the oracle signing keys and
  # the hub's operational databases; .gitignore is not a secret itself but IS a map of where
  # every secret in the private monorepo lives, and it has shipped.
  # `.env.example` is the one dotenv filename that is meant to ship (scaffold templates).
  # Real secrets live in `.env`, `.env.local`, `.env.production`, etc.
  bad="$(printf '%s\n' "$listing" | grep -Ei '(^|/)(data)/|_signing_key|signing_key$|(^|/)\.env$|(^|/)\.env\.(local|prod|production|development|dev|secret|private)($|\.)|\.pem$|\.key$|(^|/)id_rsa|\.sqlite3?$' || true)"
  # The independently shipped storage helper is source. Only its exact basename
  # may bypass the name rule; runtime data/ remains forbidden. Contents are checked
  # above, including keys disguised as Python modules.
  bad="$(printf '%s\n' "$bad" | awk '$0 ~ /(^|\/)_signing_key_storage\.py$/ && tolower($0) !~ /(^|\/)data\// {next} {print}')"
  # A `.pem` holding nothing but PUBLIC KEY blocks is a verification key, shipped on purpose:
  # histor's scanner checks the signed WARDEN quality receipt with
  # scanner/quality/quality-public-key.pem, and an sdist without it cannot build that scanner
  # (2026-10-21). Judged by CONTENT, like .gitignore below, never by name: a private key renamed
  # *-public-key.pem still carries PRIVATE and is still refused, and so is anything else in PEM.
  if [[ -n "$bad" ]]; then
    kept=""
    while IFS= read -r member; do
      [[ -z "$member" ]] && continue
      if [[ "$member" == *.pem ]]; then
        if [[ "$archive" == *.tar.gz ]]; then
          body="$(tar -xOf "$archive" "$member" 2>/dev/null || true)"
        else
          body="$(unzip -p "$archive" "$member" 2>/dev/null || true)"
        fi
        begins="$(printf '%s\n' "$body" | grep -E '^-----BEGIN ' || true)"
        if [[ -n "$begins" ]] && ! printf '%s\n' "$begins" | grep -qvx -- '-----BEGIN PUBLIC KEY-----' \
           && ! printf '%s\n' "$body" | grep -qi 'PRIVATE'; then
          continue
        fi
      fi
      kept+="$member"$'\n'
    done <<< "$bad"
    bad="${kept%$'\n'}"
  fi
  if [[ -n "$bad" ]]; then
    gate_hits+="  $archive:"$'\n'"$(printf '%s\n' "$bad" | sed 's/^/    /')"$'\n'
  fi

  # Path traversal / absolute members. pip treats these as a security violation and refuses the
  # archive, so such a distribution is not merely untidy — it cannot be installed at all from
  # source. Checked by structure rather than by name, because the offending file is usually
  # something innocuous like a README that the build reached for one directory up.
  escapes="$(printf '%s\n' "$listing" | grep -E '(^|/)\.\.(/|$)|^/' || true)"
  if [[ -n "$escapes" ]]; then
    gate_hits+="  $archive: member(s) escape the archive root — pip will refuse this"$'\n'
    gate_hits+="$(printf '%s\n' "$escapes" | sed 's/^/    /')"$'\n'
  fi

  # .gitignore is judged by CONTENT, not by name. hatchling force-includes whichever exclusion
  # file it discovered — see the note above — and it walks UP the tree to find one, so the file
  # that ships is either the package's own (harmless, and normal in an sdist) or an ancestor's
  # (a map of where every secret in a private monorepo lives, which is how the repo-root
  # 209-line file ended up inside a distribution). Comparing against the package's own file is
  # exact; matching on the filename would either miss the leak or forbid something benign.
  #
  # Only the package-root member (`<sdist-root>/.gitignore`) is the hatchling force-include.
  # Nested template `.gitignore` files (e.g. scaffolds) are package content and are ignored here.
  # Prefer `tar -xOf <exact-member>` — macOS bsdtar ignores GNU `--include=` and yields empty,
  # which falsely tripped this gate even when the package shipped its own file.
  if [[ "$archive" == *.tar.gz ]]; then
    root_gi="$(printf '%s\n' "$listing" | grep -E '^[^/]+/\.gitignore$' | head -1 || true)"
    if [[ -n "$root_gi" ]]; then
      shipped="$(tar -xOf "$archive" "$root_gi" 2>/dev/null || true)"
      own=""
      [[ -f .gitignore ]] && own="$(cat .gitignore)"
      if [[ -z "$own" || "$shipped" != "$own" ]]; then
        gate_hits+="  $archive:"$'\n'"    .gitignore came from OUTSIDE this package"
        if [[ -z "$own" ]]; then
          gate_hits+=" (this package has none of its own — add one to stop hatchling walking up)"
        fi
        gate_hits+=$'\n'
      fi
    fi
  fi
done
if [[ -n "$gate_hits" ]]; then
  cat >&2 <<EOF
error: refusing to publish — the built artifacts contain paths that must never ship.

$gate_hits
Nothing was uploaded.

For key material, a database or a .env: declare an explicit file set in $PKG/pyproject.toml.

  [tool.hatch.build.targets.sdist]
  include = ["/<package_dir>", "/tests", "/README.md", "/LICENSE", "/pyproject.toml"]

For a foreign .gitignore you need BOTH that allow-list AND a .gitignore of the package's own —
the allow-list alone is not enough, and finding that out the hard way is why this says so.
hatchling picks its exclusion list by walking UP for a .gitignore and then force-includes
whichever file it found, which bypasses both \`include\` and \`exclude\`. Give the package its own
three-line .gitignore and the walk stops there, so the file that ships is harmless.

For a member escaping the archive root: something in the build reaches outside the package
directory — usually \`readme\` or a \`package-dir\` pointing at \`../\`. Copy or symlink the file in,
or point the setting at a path inside the package. There is no flag that makes this safe; pip
rejects the archive.

If one of the paths above is genuinely meant to be published, narrow the pattern in this gate
rather than removing it — and say in the commit why it is safe.
EOF
  exit 4
fi
echo "OK no key material, .env, database or .gitignore in $(ls dist/ | tr '\n' ' ')"

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "OK dry-run — dist/ ready:"
  ls -la dist/
  exit 0
fi

if [[ "$TEST_PYPI" -eq 1 ]]; then
  TOKEN="${TESTPYPI_API_TOKEN:-${PYPI_API_TOKEN:-}}"
  REPO="testpypi"
  URL="https://test.pypi.org/legacy/"
  INDEX="https://test.pypi.org"
else
  TOKEN="${PYPI_API_TOKEN:-}"
  REPO="pypi"
  URL="https://upload.pypi.org/legacy/"
  INDEX="https://pypi.org"
fi

[[ -n "$TOKEN" ]] || {
  echo "error: set PYPI_API_TOKEN (or TESTPYPI_API_TOKEN for --testpypi)" >&2
  exit 3
}

# An interrupted upload is finished by running the same command again: files that already arrived are left out.
echo "== What $REPO still needs =="
needed="$("$PY" -I "$ROOT/scripts/pypi_files_to_upload.py" "$INDEX" dist/*)"
if [[ -z "$needed" ]]; then
  echo "OK nothing to upload: this version of $(basename "$PKG") is complete on $REPO"
  exit 0
fi
upload=()
while IFS= read -r file; do upload+=("$file"); done <<< "$needed"
printf '  %s\n' "${upload[@]}"

echo "== Upload to $REPO =="
TWINE_USERNAME=__token__ TWINE_PASSWORD="$TOKEN" \
  "$PY" -m twine upload $([[ "$VERBOSE" -eq 1 ]] && echo --verbose) --repository-url "$URL" "${upload[@]}"

echo "OK published $(basename "$PKG") to $REPO"
if [[ "$REPO" == "pypi" ]]; then
  name="$("$PY" -c "
import sys
if sys.version_info >= (3, 11):
    import tomllib
    print(tomllib.load(open('pyproject.toml','rb'))['project']['name'])
else:
    import re
    m = re.search(r'^name = \"([^\"]+)\"', open('pyproject.toml').read(), re.M)
    print(m.group(1) if m else '')
" 2>/dev/null || true)"
  [[ -z "$name" ]] && name="$(grep -E '^name = ' pyproject.toml | head -1 | sed -E 's/^name = \"([^\"]+)\".*/\1/')"
  echo "Install: python3 -m pip install $name"
fi
