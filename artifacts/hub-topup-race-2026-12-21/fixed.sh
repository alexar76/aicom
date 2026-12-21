#!/bin/sh
set -u
export HOME=/work/home PIP_CACHE_DIR=/work/home/.pip AIMARKET_TEE_SOFTWARE_OK=1 PYTHONUNBUFFERED=1 PIP_ROOT_USER_ACTION=ignore
cd /work/hub
: > /work/fixed.tsv
python -m pytest tests/test_sqlite_read_leaves_no_open_statement.py tests/test_sqlite_failed_write_unpins.py tests/test_db_backend.py -q -p no:cacheprovider > /work/logs/fixed.backend.log 2>&1; echo "backend $?" >> /work/fixed.tsv
i=0
while [ $i -lt 60 ]; do
  i=$((i+1))
  python -m pytest "tests/test_topup.py::TestExclusivity::test_racing_redemptions_credit_once" -q -p no:cacheprovider --timeout=120 > /work/logs/fixed.race.$i.log 2>&1
  echo "single $i $?" >> /work/fixed.tsv
done
i=0
while [ $i -lt 10 ]; do
  i=$((i+1))
  python -m pytest tests/test_topup.py -q -p no:cacheprovider --timeout=120 > /work/logs/fixed.file.$i.log 2>&1
  echo "file $i $?" >> /work/fixed.tsv
done
python -m pytest tests/ -q --tb=short -m "not live" -k "not cross_hub" --timeout=120 --timeout-method=thread -p no:cacheprovider > /work/logs/fixed.full.log 2>&1; echo "full $?" >> /work/fixed.tsv
echo "finished $(date -u +%FT%TZ)" >> /work/fixed.tsv
