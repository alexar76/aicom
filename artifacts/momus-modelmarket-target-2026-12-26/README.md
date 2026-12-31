# MOMUS watches modelmarket.dev, a hub that takes money · 26 December 2026 UTC

Owner: «Проверять modelmarket.dev. Добавлю в MOMUS цель modelmarket.dev, где берут деньги; копию хаба оставлю».

Until now MOMUS's only hub was a private copy that sells nothing itself: the 402 it answers is an oracle provider's.

## The probe's choice changed first

`momus/momus/targets/hub.py`, seven new tests (four fail on the previous code). In modelmarket.dev's manifest the hub's own priced
capabilities start with `math.factor@v1` and `gaia.actuate@v1`, which switches a device. The probe now

- never calls a capability whose id says it acts (`actuate`, `command`, `write`): with a broken gate the scan itself would do it;
- asks the hub's own capabilities cheapest first, so a broken gate gives away as little as possible. Routed ones keep the manifest's order.

On modelmarket.dev that is two unpaid calls a scan: `dynamis.chat.pack@v1` (422, it checks the prompt before the price) and
`weather.witness@v1` (402, `payment_required`). No free trial is used: trials need a visitor header the probe does not send.
Each 402 mints one invoice row on the hub and adds one to `aimarket_hub_payment_required_total`, about 96 a day.

## A finding here goes to a person

The target's name is `modelmarket`, not `hub`. The autopilot repairs and redeploys only what `AUTOPILOT_POLICY` names, and it does not name
this one: asked with a HIGH finding seen 50 times, the code on the server answers "a human decides". Do not add it to the policy without the owner.

## Kit

`roll.sh build` puts `hub.py` as one layer on the images both containers ran and requires `smoke.py` to pass on the new and fail on the old.
`roll.sh switch` recreates `momus-verifier` and `momus-backend` with `modelmarket|https://modelmarket.dev|hub` added to `MOMUS_EXTRA_TARGETS` (the
verifier needs it to replay a finding) and writes the same into the compose file. `roll.sh rota` adds `modelmarket` after `hub` to
`AUTOPILOT_SCAN_ROTA` and restarts `skopos-autopilot`.

## Result

Tests: 28 for this probe, all pass; MOMUS suite 589 passed, 1 failed (`test_histor_uses_identical_gate_and_trust_anchor`, which failed before
too: WARDEN's and HISTOR's copies of `check-quality-gate.mjs` differ). In the images the old probe's first call would have been `gaia.actuate@v1`.

Live 08:21:02 to 08:21:11 UTC, scan list 08:21:18. The autopilot's own run at 08:21:22 scanned `modelmarket`: one probe, no finding; the hub logged the
422 and the 402. The probe gives the same answer from inside `momus-verifier`. In both containers only `MOMUS_EXTRA_TARGETS` changed; mounts, ports
and networks are the same. The hub copy (`hub`) stays a target. Nothing was changed on modelmarket.dev.

## Rollback

Stopped containers `momus-backend-security-prev-1798273266755026395` and `momus-verifier-security-prev-1798273263772313713`, snapshots in
`/root/security-rollbacks/`. In the server's kit folder: `docker-compose.prod.yml.before` and `skopos-autopilot.env.before`. Take the target out of
`AUTOPILOT_SCAN_ROTA` before rolling the backend back, or each run asks for an unknown target (404, harmless).

## Limits and what was there before

- The probe checks one thing: a priced call without payment is refused. It pays nothing, so it says nothing about charging, refunds or payouts.
- It stops at the first decisive answer, so each scan proves the gate on one capability, not on every listing.
- The verifier does not know the targets `praxis`, `warden` and `aicom-source`: a replay of their findings answers 404 and they stay without a verdict.
- After a restart of `momus-backend` the first `aicom-source` scan takes over three minutes (195 s after the 05:49 roll as well); later ones take a second.
