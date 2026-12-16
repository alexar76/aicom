set -u
cd /work
rm -rf kit2
/work/venv/bin/hol-guard extensions generate --from snapshot --input /work/kit1/discovery.json --review /work/aimarket-oracle-gateway-review.json --output /work/kit2 > gen2.out 2>&1; echo "generate exit=$?"; tail -5 gen2.out | cut -c1-250
/work/venv/bin/hol-guard extensions validate /work/kit2 > val2.out 2>&1; echo "validate exit=$?"; tail -3 val2.out | cut -c1-200
/work/venv/bin/hol-guard extensions diff /work/kit1 /work/kit2 > diff.out 2>&1; echo "diff exit=$? (1 = kits differ, as expected)"; tail -6 diff.out | cut -c1-200
R=/work/repo/hol-guard-c7eb068f95df5edbbc8ecb63f319b1263b5cc95b
/work/venv/bin/hol-guard extensions apply /work/kit2 --repo $R > plan.out 2>&1; echo "apply (plan) exit=$?"; cat plan.out | cut -c1-240 | head -40
