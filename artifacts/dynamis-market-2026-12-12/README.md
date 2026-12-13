# DYNAMIS market rollout, 2026-12-12

Owner's request (12-12): "все под ключ делаем и пробуем сформировать рынок", the market shared by the whole federation
for providers that serve outside buyers, then "проработай защиту". Code: main 456b3f035..34e39b018 (pushed to Gitea).
Protection model: `dynamis/docs/market-security.md`.

## What went live

| Service | Image | Rolled | Rollback |
|---|---|---|---|
| relay + store, competing-lab `/opt/dynamis` | `dynamis-server:market-34e39b018` (built from `git archive main`, `releases/market-34e39b018/server`) | 15:17 UTC (`relay_roll.sh`) | `cp releases/market-34e39b018/docker-compose.before.yml docker-compose.yml && docker compose up -d --no-deps server store` (previous `dynamis-server:private-models-2650025c5`) |
| federation node, competing-lab | `dynamis-node:market-34e39b018` = `meter-91e36ee91` + `node-paid.toml` | 15:21 UTC | `cp releases/market-34e39b018/docker-compose.before-node.yml docker-compose.yml && cp releases/market-34e39b018/node.toml.before node/node.toml && docker compose up -d --no-deps node` |
| apex hub, factory-vps | `modelmarket-hub:dynamis-market-34e39b018` = `sha256:92d2855f3393…` (overlay of 5 files equal to main, FROM `sic-listing-20261212`) | 15:20:31 UTC by `roll_apex.sh` right after a payout run (borrower themis only) | `bash /root/hub-dynamis-market-20261212/roll_apex.sh modelmarket-hub:sic-listing-20261212`, previous container `modelmarket-hub-security-prev-1797088832417052715`, DB backup `/root/hub-backups/modelmarket-hub-pre-compactsig-20261212T152031Z.db` |

Before rolling: the relay's running files equal main except comment-only lines in `store.py` (3eb934ec0); the hub's
five files equal main (hashes in `hub-kit/expect.txt`). Open alerts at the time: oracle and pingblip disks only.

Settings added:
- relay: `DYNAMIS_ENROLLMENT=probation`, `DYNAMIS_MODELMARKET_SIGNER_PQ_PUBKEY` (the hub's ML-DSA-65 key from its
  well-known), `DYNAMIS_CHECKS_FILE` and `DYNAMIS_RELAY_KEY_FILE` in `/app/operator` (the relay's hybrid key,
  `relay-signing-key.json`, 0600: back it up with the operator folder).
- hub (`rollout_container.py --set`, file `/root/hub-dynamis-market-20261212/set.env`): `AIMARKET_DYNAMIS_PACK_PROVIDER=market`,
  `AIMARKET_DYNAMIS_RELAY_PUBKEY`, `AIMARKET_DYNAMIS_RELAY_PQ_PUBKEY` (from `https://dynamis.modelmarket.dev/v1/relay/key`).

## Checked after

- Tests: hub 4540 passed / 70 skipped; relay 62 passed.
- `https://dynamis.modelmarket.dev/`, `/earnings`, `/share` (5 languages), `/v1/checks`, `/v1/relay/key` (ed25519 +
  ml-dsa-65), `/v1/market/totals` 200; hub `/ai-market/v2/dynamis/stats` and `/dynamis/provider/key/message` 200;
  hub health 200, 0 restarts, payout timer active.
- Search on modelmarket.dev lists `dynamis.chat.pack@v1` "Dynamis chat on the open GPU market", $0.00006, payout to
  the hub's recipient.
- An unpaid pack invoke made the hub send a hybrid-signed quote: the relay accepted it (503 "no ready paid provider",
  not 404), so both halves verified with the PQ key pinned.
- Node well-known: one capability `dynamis.status@v1`, hybrid-signed; the free chat/embed entries that answered 503
  since paid mode are gone.

## Not done

- No paid call ran end to end: no provider is ready (the owner's Mac is paused and announces no wallet; the laptop is
  offline). The first real sale also proves the relay-signature check on the hub with money.
- `/dynamis/stats` counts 5 earlier captures (tests before payouts existed); providers credited 0.
