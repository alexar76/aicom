#!/bin/sh
# One-shot (owner allowed py-spy, 2026-12-13): 60 s of non-blocking stack samples of HISTOR during the nightly crawl.
O=/root/histor-0147-20261213/night-profile-$(date -u +%Y%m%dT%H%MZ).txt
curl -s localhost:9490/api/v1/stats > ${O%.txt}-stats.json
docker run --rm --pid=container:histor-histor-1 --cap-add=SYS_PTRACE python:3.12-slim sh -c "pip install -q --only-binary=:all: py-spy==0.4.0 2>/dev/null; P=\$(for d in /proc/[0-9]*; do grep -q histor \$d/cmdline 2>/dev/null && grep -q serve \$d/cmdline && basename \$d; done | head -1); py-spy record --nonblocking --pid \$P --duration 60 --rate 50 --format raw --output /tmp/p.txt >/dev/null 2>&1; cat /tmp/p.txt" > $O
