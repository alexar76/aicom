set -u
cd /work
rm -rf kit1 kit2
/work/venv362/bin/hol-guard extensions generate --from mcp --input /work/tools-list.json \
  --slug aimarket-oracle-gateway --launcher uvx --package aimarket-oracle-gateway \
  --name 'AIMarket Oracle Gateway' --publisher io.github.alexar76 --publisher-name 'AIMarket (alexar76)' \
  --homepage https://github.com/alexar76/aimarket-oracle-gateway --upstream-version 0.4.0 --license MIT \
  --description 'Pay-per-call verifiable oracle tools (randomness, delay functions, reputation, routing, risk and others) served through a configured AIMarket hub or oracle URL. Reviews the 35 oracle calls: each sends its arguments to that endpoint and is a metered paid call. The local catalogue tool list_oracle_capabilities inherits Guard defaults. External and off until locally enabled.' \
  --output /work/kit1 > gen1.out 2>&1; echo "generate exit=$?"
tail -25 gen1.out | cut -c1-220
ls -la kit1 2>/dev/null | cut -c30-100
/work/venv362/bin/hol-guard extensions validate /work/kit1 > val1.out 2>&1; echo "validate exit=$?"; tail -6 val1.out | cut -c1-220
