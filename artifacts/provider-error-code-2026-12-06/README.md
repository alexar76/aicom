# Provider error code for buyers: rolled to the six hubs, 2026-12-06

Owner: «Да, перекатить» (after main `a8430c186`, aimarket-hub 3.22.9 prep).

## The change

Since f80d7ee4a (2026-12-02) the hub has not forwarded a provider's error body. The aim was to keep a private
service's text away from buyers, but that also dropped the provider's stable error code. A buyer got
`Provider returned 402` and could not tell `allowance_required` from `daily_cap_reached`.
`aimarket_hub/provider_errors.py` now passes on the code alone. It reads `error`, `code` or `error.code` and accepts
only a short identifier of letters, digits and underscores, for example
`Provider returned 402 (allowance_required)`. Local and federated invokes use the same rule. Free text, numbers,
hosts and paths still stay with the hub. Tests: `tests/test_provider_errors.py`, `tests/test_private_grant_not_public.py`.
Whole hub suite before the roll: 4,560 passed, 0 failed.

## Files per hub

- Apex (modelmarket.dev): the running `local_delivery.py` and `federated_delivery.py` equal main before the change.
  So `kit/hub-apex/files/` holds main's new files and the new `provider_errors.py`.
- The other five (hub.modelmarket.dev, hunt, uni, hub.attestedmemory.net, independentai.network/hub) run one older
  version of both files (`running-before-5-hubs/`, sha256 `7ed4393d…` and `cf31bc74…`). `kit/hub-five/files/` is that
  version with `provider_errors.patch` applied: the import and one changed line in each file.
- `build.sh` checked the running hashes (`expect.txt`) and that no container held files its image lacks. `smoke.py`
  passed in every new image and failed in every running one (`No module named 'aimarket_hub.provider_errors'`).
  Independent: `kit/indep/indep_provcode.sh` copies the running venv, adds the three files and switches through a
  drop-in. Its smoke passed in the new venv and failed in the old one.

Server folder on every host: `/root/hub-provcode-20261206`.

## Rollout (server clocks, UTC)

Open alerts were read first: 199/199 ok.

| hub | host, unit | switched | new | previous (rollback) | DB copy |
|---|---|---|---|---|---|
| modelmarket.dev | factory-vps `modelmarket-hub` (right after a payout run, only themis borrowing) | 20:08:57 | `modelmarket-hub:3.22.0-provcode-20261206` | `modelmarket-hub:3.22.0-notahub-20261206`, `modelmarket-hub-security-prev-1796587738789153970` | `/root/hub-backups/modelmarket-hub-pre-provcode-20261206T200857Z.db` |
| uni.modelmarket.dev | factory-vps `modelmarket-hub-uni` | 20:09:58 | `provcode-20261206:modelmarket-hub-uni` | `notahub-20261206:modelmarket-hub-uni`, `modelmarket-hub-uni-security-prev-1796587800526831539` | `…/modelmarket-hub-uni-pre-provcode-20261206T200958Z.db` |
| hub.modelmarket.dev | competing-lab `modelmarket-hub` | 20:10:09 | `provcode-20261206:modelmarket-hub` | `notahub-20261206:modelmarket-hub`, `modelmarket-hub-security-prev-1796587810064608659` | `…/modelmarket-hub-pre-provcode-20261206T201009Z.db` |
| hunt.modelmarket.dev | competing-lab `signal-hunt-hub-1` | 20:10:18 | `provcode-20261206:signal-hunt-hub-1` | `notahub-20261206:signal-hunt-hub-1`, `signal-hunt-hub-1-security-prev-1796587819007881202` | `…/signal-hunt-hub-1-pre-provcode-20261206T201018Z.dump` |
| hub.attestedmemory.net | attested `attested-memory-hub-hub-1` | 20:10:29 | `provcode-20261206:attested-memory-hub-hub-1` | `notahub-20261206:attested-memory-hub-hub-1`, `attested-memory-hub-hub-1-security-prev-1796587830640221058` | `…/attested-memory-hub-hub-1-pre-provcode-20261206T201029Z.dump` |
| independentai.network/hub | indep `independentai-hub.service` | 20:10:45 | venv `/opt/independentai/venvs/hub-provcode-20261206`, drop-in `zzzzzz-provcode-20261206.conf` | `./indep_provcode.sh rollback` (venv `hub-notahub-20261206`) | none (Postgres; no migration) |

Checks after the roll:
- health, well-known, manifest and federation peers return 200 on all six public URLs;
- containers are healthy with 0 restarts, themis is healthy and the payout unit has not failed;
- every container holds `provider_errors.py` (`4eecd7c8…`), and both invoke parts call it;
- Independent is active, with no traceback;
- the apex log shows only the crawler's usual 404 lines.

Not checked: a live failed invoke. That would mean paying or provoking a provider's refusal, so the smoke test
covers it instead. Logs: `logs/`.

## Rollback

Any container: `cd /root/hub-provcode-20261206 && bash roll_hub.sh <container> <previous image from the table>
<health URL> [<postgres container>]`.
- Health URLs, path `/ai-market/v2/health`: apex `127.0.0.1:9083`, plus `127.0.0.1:9460/health`, run right after a
  payout run as `roll_apex.sh` waits for; uni `9183`; canary `9083`; hunt `9084` with `signal-hunt-postgres-1`;
  attested `9084` with `attested-memory-hub-postgres-1`.
- Independent: `cd /root/hub-provcode-20261206 && ./indep_provcode.sh rollback`.
