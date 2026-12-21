#!/bin/sh
set -u
export HOME=/work/home PIP_CACHE_DIR=/work/home/.pip AIMARKET_TEE_SOFTWARE_OK=1 PYTHONUNBUFFERED=1 PIP_ROOT_USER_ACTION=ignore PYTHONPATH=/work
cd /work/hub
pip install -q -e ".[dev,escrow]" ./plugins/aimarket-provenance "aimarket-agent==2.5.1" > /work/logs/install3.log 2>&1; echo "install $?" > /work/dbg.tsv
python -V >> /work/dbg.tsv; python -c "import sqlite3; print(\"sqlite\", sqlite3.sqlite_version)" >> /work/dbg.tsv
i=0
while [ $i -lt 12 ]; do
  i=$((i+1))
  python -m pytest -p racedbg "tests/test_topup.py::TestExclusivity::test_racing_redemptions_credit_once" -q -p no:cacheprovider --timeout=120 > /work/logs/dbg.$i.log 2>&1
  echo "dbg $i $?" >> /work/dbg.tsv
done
echo "finished $(date -u +%FT%TZ)" >> /work/dbg.tsv
