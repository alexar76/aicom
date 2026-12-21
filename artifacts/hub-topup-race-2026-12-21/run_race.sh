#!/bin/sh
set -u
export HOME=/work/home PIP_CACHE_DIR=/work/home/.pip AIMARKET_TEE_SOFTWARE_OK=1 PYTHONUNBUFFERED=1 PIP_ROOT_USER_ACTION=ignore
cd /work/hub
pip install -q -e ".[dev,escrow]" ./plugins/aimarket-provenance "aimarket-agent==2.5.1" > /work/logs/install2.log 2>&1
: > /work/race.tsv
i=0
while [ $i -lt 30 ]; do
  i=$((i+1))
  python -m pytest "tests/test_topup.py::TestExclusivity::test_racing_redemptions_credit_once" -q -p no:cacheprovider --timeout=120 > /work/logs/race.$i.log 2>&1
  echo "single	$i	$?" >> /work/race.tsv
done
i=0
while [ $i -lt 5 ]; do
  i=$((i+1))
  python -m pytest tests/test_topup.py -q -p no:cacheprovider --timeout=120 > /work/logs/file.$i.log 2>&1
  echo "file	$i	$?" >> /work/race.tsv
done
echo "finished	$(date -u +%FT%TZ)" >> /work/race.tsv
