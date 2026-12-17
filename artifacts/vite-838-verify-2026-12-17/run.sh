#!/bin/sh
# Inside the sandbox: for each tree install the development dependencies of its lock and run its build and unit tests.
#   run.sh new|old dir...      "old" puts the package.json and lock of the parent commit over the tree first.
set -u
mode="$1"; shift
export CI=1 NEXT_TELEMETRY_DISABLED=1
for d in "$@"; do
  id=$(echo "$d" | tr '/' '_'); L=/work/logs/$mode.$id; cd /work/tree/$d || continue
  export HOME=/work/home
  if [ "$mode" = old ]; then cp /work/old/$d/package.json /work/old/$d/package-lock.json .; else cp /work/newpkg/$d/package.json /work/newpkg/$d/package-lock.json .; fi
  rm -rf node_modules dist .next build
  step() { name="$1"; shift; "$@" > "$L.$name.log" 2>&1; echo "$mode	$d	$name	$?" >> /work/results.tsv; }
  step install npm ci --ignore-scripts --no-audit --no-fund
  echo "$mode	$d	versions	$(node -p "try{'vite '+require('./node_modules/vite/package.json').version}catch(e){'vite missing'}") $(node -p "try{'vitest '+require('./node_modules/vitest/package.json').version}catch(e){''}")" >> /work/results.tsv
  has() { node -e "process.exit((require('./package.json').scripts||{})['$1']?0:1)"; }
  if [ "$d" = web/frontend ]; then
    step vitest npx vitest run
    step typecheck npm run -s typecheck
  else
    has build && step build npm run -s build
    has typecheck && step typecheck npm run -s typecheck
    has test && step vitest npx vitest run
  fi
  rm -rf node_modules /work/home/.npm/_cacache
done
echo "$mode finished $(date -u +%FT%TZ)" >> /work/results.tsv
