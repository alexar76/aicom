#!/usr/bin/env bash
# Stage log v2's switch-day settings beside the live ones. Changes nothing that runs.
#   ./stage.sh      (on histor-new)  -> /opt/histor-log-v2/switch-20261220/{compose.yml,operator.env}
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; S=/opt/histor-log-v2/switch-20261220
install -d -m 700 "$S"
# Operator env: v2's own lines, plus the crawl-side settings of the main log. Left out on purpose:
# PUBLIC_BASE/PROFILE/POSTGRES (compose), PQC + CHECKPOINT_MLDSA44 (v2 has no ML-DSA key; a decision of its own),
# WITNESS_LOGS (HISTOR's witness for Canari stays on the old log's key), HEAD_WITNESS/WAL (v2 has its own),
# RECEIPT_ISSUERS (receipts log: decided separately), OPERATOR_TOKEN (v2 keeps its own).
keep='^(HISTOR_CLASSIFIER_MODEL|HISTOR_CLASSIFIER_BASE_URL|HISTOR_CLASSIFIER_MAX_PER_CRAWL|DEEPSEEK_API_KEY|HISTOR_SANDBOX(_[0-9])?_(TOKEN|URL|CERT_SHA256|CONCURRENCY)|HISTOR_SANDBOX_MAX_PER_CRAWL|HISTOR_SITEMAP_EXTRA|HISTOR_REVISION_SOURCES|HISTOR_SUBREGISTRY|HISTOR_CRAWL_WORKERS)='
umask 077
{ cat /opt/histor-log-v2/operator.env; echo; echo "# copied from /opt/histor/.env by stage.sh $(date -u +%FT%TZ)"; grep -E "$keep" /opt/histor/.env; } > "$S/operator.env"
cp "$D/compose.switch.yml" "$S/compose.yml"
cd "$S"
docker compose -p histor-log-v2 -f compose.yml --env-file /opt/histor-log-v2/.env config -q && echo "compose config: valid"
echo "variables in staged operator.env (names only):"; sed -n 's/^\([A-Z0-9_]*\)=.*/\1/p' operator.env | sort | tr '\n' ' '; echo
diff <(sed -n 's/^\([A-Z0-9_]*\)=.*/\1/p' /opt/histor/.env | sort) <(sed -n 's/^\([A-Z0-9_]*\)=.*/\1/p' operator.env | sort) | sed -n "s/^< /only in main log (handled in compose or kept out on purpose): /p" || true
