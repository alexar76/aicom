#!/bin/sh
# Inside the sandbox. run.sh old|new : for ARGUS and okx-a2mcp install from the lock of that side and run their checks.
set -u
mode="$1"; export CI=1 HOME=/work/home
for d in argus okx-a2mcp; do
  L=/work/logs/$mode.$d; cd /work/tree/$d
  if [ "$mode" = old ]; then cp /work/old/$d/package.json /work/old/$d/package-lock.json .; else cp /work/newpkg/$d/package.json /work/newpkg/$d/package-lock.json .; fi
  rm -rf node_modules dist
  step() { name="$1"; shift; "$@" > "$L.$name.log" 2>&1; echo "$mode	$d	$name	$?" >> /work/results.tsv; }
  step install npm ci --ignore-scripts --no-audit --no-fund
  echo "$mode	$d	warden	$(node -p "require('./node_modules/@aimarket/warden/package.json').version")" >> /work/results.tsv
  if [ "$d" = argus ]; then
    step typecheck npm run -s typecheck
    step build npm run -s build
    step test npx vitest run
  else
    step test npm test
  fi
  rm -rf node_modules
done
echo "$mode finished $(date -u +%FT%TZ)" >> /work/results.tsv
