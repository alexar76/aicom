# Repair loop on admin-vps: ticket accounting and limits · 26 December 2026 UTC

Owner: «Выкатить на admin-vps. Обновлю три службы починки и задам ключ чтения; пароль и упражнение не трогаю».

## What runs now

| Service | Image or files | Since (UTC) |
|---|---|---|
| `skopos-remediation` | `repair-loop-20261226:skopos-remediation` | 10:55:59 |
| `remediation-fixer` | `repair-loop-20261226:remediation-fixer` | 10:56:02 |
| `skopos-autopilot` | `autopilot.py`, `health.py` in `/root/aicom/skopos` | 10:56:10 |

One layer on the images that ran before. Every file replaced was byte for byte the version the change was made from, or an older one named here.

- Conductor: `a2a_ingress.py`, `conductor.py`, `health.py`, `autopilot.py`.
- Fixer: `remediation_fix.py`, `api/remediation.py`, and from main also `core/pipeline_cost_guard.py` with `core/procurement_store.py`, which
  the new budget check needs and the image lacked. `api/remediation.py` also brings an earlier change: an unexpected error reaches the
  conductor as its type only, without the text.
- Settings: `SKOPOS_READER_TOKEN` (conductor, `.env` and one compose line) and `AUTOPILOT_CONDUCTOR_TOKEN` (autopilot). One random value, made
  on the server, never printed. Limits stay as they were: 8 a day, 3 per component. Practice targets get the default, 3 a day together.

Left out, because this roll does not touch them: other files in both images and in `/root/aicom/skopos` that lag behind main. In the loop itself those
are `git_push.py` (a comment) and `fleet_relay.py` (a check of the content type) in the conductor.

## Found before the roll

The live conductor has `SKOPOS_EXPERIMENTAL_AUTO_MERGE=1`, and the canary's job, stuck since 30 August, starts again with the new code. A repaired canary
on main would leave MOMUS without its test target, so the conductor now never merges a canary branch (`NEVER_MERGED`, tested).

## Checked

- `smoke_conductor.py` and `smoke_fixer.py` pass in the new images and fail in the old ones.
- First pass at 10:59:18: every read of a job answers 200 (403 since 11 September); without the token still 403. Two canary slots, of 25 December 17:10 and
  26 December 08:24, were given back, the first since 11 September.
- Nothing was sent in that pass: praxis had used three practice slots in 24 hours, `aicom-source` three of its own at 10:52, by the old code.
  `mom-5ae46e61c5e84605` is held as "waiting for a person", with its branch named.
- The live fixer answers for both accounts of December, `hub` and `praxis`; the old account at 5.0001 USD stops nobody.
- Env names of both containers are the same as before, plus the token.

## Not seen yet

No ticket has gone through the new conductor and fixer on the server. The next practice slot is free after 15:52 UTC on 26 December. The canary or praxis
takes it, and that is the first live run of "picked up after a restart" and of the new account. A canary build that MOMUS accepts is deployed over the
live canary, as the settings have allowed since August; it is only never merged.

Not touched: the Gitea password of the deploy hands, the praxis drill, the rejected fix branches.

## Rollback

`/root/repair-loop-20261226/roll.sh rollback-conductor | rollback-fixer | rollback-autopilot`. Previous containers are kept, stopped:
`skopos-remediation-security-prev-1798282558769847270`, `remediation-fixer-security-prev-1798282562126480275`. The settings files from before are in the
same folder as `*.before`; the token may stay, the old code ignores it.
