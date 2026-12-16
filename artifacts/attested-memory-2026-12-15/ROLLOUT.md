# Attested Memory deployment and client 0.4.0, 15 December 2026

Production host attested, Compose project /opt/aicom/attested/attested-memory-hub. Times in UTC.

## Production

Deployed main bd277ced1 from the tree at 8f385a407. Before the roll, 13 Memory Market and 8 Provenance Ledger Python modules were hashed in both /app/src and the installed site-packages directories. The two changed files matched 0444723c0. Every other module and the host checkpoint helper and systemd service/timer matched main. See [the preflight](before.txt). The live Compose file includes split database settings and a stale Hub image reference. Only the two target image tags changed. Hub, PostgreSQL and Truth Layer container IDs stayed unchanged. No schema migration.

| Service | New image under attested-dbsplit | SHA-256 image ID | Changed module |
|---|---|---|---|
| Provenance Ledger | provenance-ledger-bd277ced1 | 6216b17262aaf8165e4bb4fc1daae553adac5d0fc68b54cab615cc37af4ff4d0 | provenance_ledger/store.py |
| Memory Market | memory-market-bd277ced1 | 19a8f3940ac9a3a24363130e7b8673726e7895402e5d4c774bf7ff8a841625a1 | memory_market/reconcile_provenance.py |

The host kit at /root/am-20261215-bd277ced1 has the two build contexts based on the previous images, module hashes, the previous Compose file and retained heads, and custom-format dumps of attested_market and attested_provenance. Checksums and pg_restore table-of-contents checks passed. No restore was performed.

- 20:00:15–20:00:37. Ledger first, then market. Docker health and local /healthz passed for both. Both databases healthy, 3 and 5 hub capabilities published respectively. Ledger reported hybrid-ml-dsa-65. All installed and source module hashes matched main. The retained checkpoint check matched 11 of 11 before deployment and again after each replacement, zero unreachable and zero mismatches.
- 20:02:30. The exact wheel below ran inside Memory Market in an isolated Python process with a read-only PostgreSQL transaction, public keys from the local ledger manifest, and the saved pre-roll heads. Verified 12 hybrid receipts for 11 memories. A separate verified export returned 11 heads. Timer active. No new baseline created.
- Homepage and three public manifests responded. MCP tools/list returned 13 tools, market_search returned receipt.verify@v1. Public /healthz on hub, memory and provenance and /health on hub returned 404. Health was checked on loopback and via Docker.
- Post-roll Compose SHA-256 is 6f959d7091640b8cc109ee9807afa0425e7642d6af2691e775ea8084c888b107.

For rollback on attested, first confirm the two running images still match this release. Restore only the two previous tags, retaining any subsequent unrelated Compose edits and the current checkpoint.

```sh
cd /opt/aicom/attested/attested-memory-hub
sed -i -e 's|image: attested-dbsplit:memory-market-bd277ced1$|image: attested-dbsplit:memory-market-0444723c0|' \
       -e 's|image: attested-dbsplit:provenance-ledger-bd277ced1$|image: attested-dbsplit:provenance-ledger-0444723c0|' docker-compose.yml
docker compose config --quiet && docker compose up -d --no-deps --no-build --pull never --wait provenance-ledger memory-market
docker compose exec -T memory-market python -m memory_market.reconcile_provenance --check --against - < /var/lib/attested-provenance-reconcile/heads.json
```

## PyPI release pending

Package attested-memory, version 0.4.0, client source 930128dee. Built with uv from the tracked client files only. Both distributions passed twine check --strict. All packaged Python sources matched the release tree. On Python 3.12.13 with cryptography 50.0.2 the installed wheel passed 7 standalone tests and 24 combined client and provenance tests including those 7. CLI version 0.4.0. [Checksums](wheels/SHA256SUMS).

The initial wheel upload returned HTTP 403. PyPI still listed 0.3.0 and the 0.4.0 endpoint returned 404. For a fresh project token, run the following from the monorepo root. Twine prompts for the token. Verify the resulting hashes at https://pypi.org/pypi/attested-memory/0.4.0/json.

```sh
cd artifacts/attested-memory-2026-12-15/wheels
shasum -a 256 -c SHA256SUMS && \
  ~/.cache/aicom-publish/venv-3.12/bin/python -m twine upload --config-file /dev/null --username __token__ \
  --repository-url https://upload.pypi.org/legacy/ attested_memory-0.4.0-py3-none-any.whl attested_memory-0.4.0.tar.gz
```
