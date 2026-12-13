# DYNAMIS: isolated providers for placements, buyer label on the tape (2026-12-12)

## Requests

The owner's requests, 2026-12-12:
- «делай все»: the four refinements to the isolation advice for providers. Make placements require an isolated
  engine, cover the engine as well as the agent, give per-OS setups, close the local network, rotate keys.
- «Да, поручи»: close the gap found by the paid test call of 12:13 UTC. The direct paid route paid no provider and
  wrote no tape row. This request came through the parent session.

## The payout gap was closed by another session

While this session wrote its fix (`2da33d453`, not landed), another session landed and rolled `456b3f035`
("DYNAMIS pays its providers"), live since 15:17–15:20 UTC. See `artifacts/dynamis-market-2026-12-12/`.

Checked against the owner's points:
- **Split.** Each paid chat credits the provider's own tariff to a publisher account opened per payout wallet.
  `seller_shares` uses `capture_hold` with an unpinned share. The rest stays with the operator as the DYNAMIS fee.
- **Minimum charge.** The provider's share is `min(charged, charge_units(tokens, provider_rate))`, so a charge of
  $0.00001 goes to the provider whole.
- **Failed call.** The hold is released, nobody is credited, and the tape gets a `fail` row at $0.
- **No on-chain money from granted credits.** Withdrawals pay `min(balance, publisher_cash)`. Cash accrues only for
  the part a buyer paid in USDC on Base.
- **One defect, fixed here in `82e053696`.** The tape row had no consumer label. It defaulted to `local`, an operator
  label, so an outside buyer's paid DYNAMIS call counted as the operator's own traffic. The row now names
  `account:<id>` and the caller class, like every other credit call.

## Isolation (main `bcbb91bf3`, agent 0.2.1)

- **Agent: `-isolation machine|vm|user`.**
  - Without it, placements stay off and the placement handler refuses before fetching anything.
  - `user` refuses root, accounts in `admin`/`sudo`/`wheel`, and accounts whose groups cannot be read. The macOS
    installer's sandbox forbids `id -Gn`, and that agent runs in the owner's own account.
- **Relay.** Refuses placements to providers that declare no isolation (agent 0.2.0 declares none). Each placement
  records the declared mode with `isolationVerified: false`.
- **Guide.** `dynamis/docs/isolated-provider(.ru).md`. The nftables rule was checked with `nft -c`.
- **Tests.** Relay 62 passed. Agent `go test` ok, `go vet` clean for darwin and windows, builds for
  windows/linux/darwin. Hub: affected files 923 passed / 3 skipped.

## Rolled

| Service | Image | Time (UTC) | Rollback |
|---|---|---|---|
| relay, competing-lab `/opt/dynamis` (server only; store unchanged on `market-34e39b018`) | `dynamis-server:isolation-3ced8d680` (from `git archive main`) | 15:28:09 | `cd /opt/dynamis && cp releases/isolation-3ced8d680/docker-compose.before.yml docker-compose.yml && docker compose up -d --force-recreate --no-deps --no-build server` (previous `dynamis-server:market-34e39b018`) |
| apex hub, factory-vps | `modelmarket-hub:dynamis-tape-label-82e053696` = `sha256:fd209744229f…`; overlay of `api.py` and `hub_routes/dynamis_billing.py` (equal to main), FROM `dynamis-market-34e39b018` | 15:30:24 by `roll_apex.sh`, right after a payout run (borrower: themis only) | `bash /root/hub-dynamis-tape-label-20261212/roll_apex.sh modelmarket-hub:dynamis-market-34e39b018`; previous container `modelmarket-hub-security-prev-1797089425085749359`; DB backup `/root/hub-backups/modelmarket-hub-pre-compactsig-20261212T153024Z.db` |

**Before rolling:**
- The running relay's 39 files equalled the `34e39b018` tree. Main changed only `private.py` and `protocol.py` since.
- The hub's two files equalled main before `82e053696`.
- No open alerts in the last 6 h.
- Hub environment was carried over and nothing new was set (`set_env_names: []`).

**Checked after:**
- Relay: `/healthz`, `/v1/privacy`, `/v1/providers`, `/market/v1/models`, `/store/healthz` all 200; healthy, 0
  restarts; container files equal main.
- Hub and THEMIS: healthy, 0 restarts; the next payout run (15:31:29 UTC) exited 0.
- Paid route, with no money moved:
  - `/ai-market/v2/dynamis/stats` 200;
  - no key: 401;
  - the test buyer's key with an unknown model: 503 at the quote, before any hold;
  - the test buyer's balance is unchanged at $0.00999.

## Not done

- **No live paid call after the fix.** The test provider on the Mac stopped at 13:10 UTC: the app ended the session's
  background processes. The owner asked not to restart it without asking. The laptop provider is offline. The owner
  allowed at most 2 more calls.
- **Tape label for our test buyer.** Before such a call, `acct_d77c70558580e4bc` should be added to `self.accounts` in
  the hub's `ecosystem.json`, so that the test row is counted as our own traffic. That edit was refused to this
  session and is left to the owner.

## Test buyer marked as ours (owner: «Да, разрешаю»)

- **Demand watch.** `acct_d77c70558580e4bc` is in `OWN_ACCOUNTS` of `scripts/demand_watch.py` (main `7d8fe69c2`).
  The running file on skopos-vps equalled main before the change. The new file is installed and the old one kept as
  `/usr/local/lib/aicom-alert/demand_watch.py.before-20261212`. Checked: `own_callers()` contains the account.
- **Apex hub `ecosystem.json`.** The file is not in the repository: it lives in the hub's data volume. It got one
  entry in `self.accounts` at 16:40 UTC; the previous file is kept beside it as `ecosystem.json.before-dynamis-e2e-20261212`.
  The hub reloaded it with status `ok`, 9 own accounts and 0 problems. `account:acct_d77c70558580e4bc` now classifies
  as `operator_self`, while an unknown account stays `external`.
- **First attempt.** The first command stopped before writing, because the list mixes plain strings and
  `{value, note}` objects. The file was confirmed unchanged before the corrected command ran.
