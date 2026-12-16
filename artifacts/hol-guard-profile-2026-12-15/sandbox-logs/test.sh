set -u
cd /work
R=/work/repo/hol-guard-c7eb068f95df5edbbc8ecb63f319b1263b5cc95b
/work/venv/bin/pip install --no-input --disable-pip-version-check pytest jsonschema > /work/pip2.log 2>&1; echo "pip exit=$?"
cd $R
ls tests | grep -i "mcp_server_contribution\|mcp_contribution" | head
PYTHONPATH=$R/src /work/venv/bin/python -m pytest -q -x --no-header -p no:cacheprovider tests/test_guard_mcp_server_contribution.py > /work/pytest.out 2>&1; echo "pytest exit=$?"
tail -25 /work/pytest.out | cut -c1-240
