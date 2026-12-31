# Repair loop on admin-vps: "the source is already right" · 26 December 2026 UTC

Owner: «Выкатить», after «Научить отказу: фабрика сможет ответить "код уже верный"». The change is `7cd0f51a2`.

## What runs now

| Service | Runs from | Since (UTC) | Files from main |
|---|---|---|---|
| `skopos-remediation` | image `repair-already-right-20261226:skopos-remediation` | 21:19:29 | `conductor.py`, `health.py`, `autopilot.py` |
| `skopos-autopilot` (systemd) | host tree `/root/aicom/skopos` | 21:19:31 | `autopilot.py`, `health.py` |
| `remediation-fixer` | image `repair-already-right-20261226:remediation-fixer` | 21:19:37 | `remediation_fix.py`, `remediation_patch_checks.py`, `remediation_code_guides.py` |

In this order, so that the conductor and the autopilot knew the answer before the fixer could give it. One layer on the images that ran
before; every replaced file was the version the change was made from. The smoke checks pass on the new files and fail on the old ones, for
the autopilot on a copy of the host's tree. Both compose files name the new images.

No ticket was in progress. One job said `fixing`: the canary's `mom-32652c6b066e47a8`, cut off on 30 August, with nobody behind it. The
conductor reopens it by itself at its next ticket.

Left out: `conductor.py` in the host's tree is older than main. The autopilot does not import it; the conductor runs from its image.

## Checked after the switch

- All three run without a restart, `/health` answers 200, no errors in the logs of the conductor and the fixer.
- Models as before: `deepseek-flash`, then `qwen/qwen4-max`.
- For a finding in source, MOMUS's rule can run inside the fixer, so "already right" is checked there and not only claimed.
- `praxis` and `momus-canary` were not touched. The praxis drill stays open.

## First evening (22:38 UTC): no praxis ticket yet, and builds for the canary cannot work

- Praxis was not sent. Practice targets share 3 tickets in any 24 hours; praxis had 10:01 and 16:03, the canary took 22:11. The next place is
  free after 10:01 UTC on 27 December, for either of the two. So the new answer has still not been seen on a live ticket.
- The canary's ticket was the first since 30 August to reach a build. The model answered three times (22:12, 22:15, 22:17), each patch was
  pushed (branches 79-81), each build failed the same way, before the patch was read:
  `failed to update builder last activity time: open /root/.docker/buildx/activity/...: read-only file system`.
- Cause: `skopos-deploy-hand.service` runs with `ProtectHome=read-only`; `docker-buildx-plugin`, installed on 31 October, writes to
  `/root/.docker/buildx`. Repeated in a temporary unit with the same limits: fails; with `BUILDX_CONFIG` in the service's own folder
  `/var/lib/skopos-deploy-hand` the same build passes, and `/root` stays closed.
- Scope: only the canary. This service also lists WARDEN, whose old-host promotion is switched off. Praxis and GAIA have their own
  build services without that limit.
- Left as it is, by the owner's decision of 27 December: the canary is not sent for repair at all (next section).

## 27 December, 06:31 UTC: the canary is no longer sent for repair

Owner: «не слать». The canary is broken on purpose, so that MOMUS has something to find. A source fix that got through would end that, and
until now only the broken build stood in the way. `canary` is out of `DEFAULT_POLICY` in `autopilot.py` and out of `AUTOPILOT_POLICY` in
`/etc/skopos-autopilot.env`; nothing else in that file changed. It stays in the scan list, so the finding stays open and visible. The three
practice tickets in 24 hours are now praxis's alone.

Checked on the server with its own settings: canary and momus-canary are refused ("no dispatch policy - a human decides"), praxis is sent.
The copy of `autopilot.py` inside the `skopos-remediation` image is one version older; the autopilot does not run there.
Undo: `/root/repair-already-right-20261226/no-canary/no-canary.sh rollback`, and before any `roll.sh rollback-autopilot`.

## 27 December, 10:11 UTC: the first live "already right"

The praxis ticket (`mom-4ca2d55f8ae64e80`) was opened again at 10:11:51 UTC. One question to the model, and 46 seconds later it was closed:
"praxis/praxis.py already does what the check asks: Already signs over Signer.manifest_canonical". No patch, no push, no build; a person has it.

The answer is right. Main signs over `Signer.manifest_canonical` (`praxis/praxis.py`, line 97). The running container still has the old code,
which signs over `json.dumps`, so MOMUS keeps finding the fault: it is in the container, not in the source. The container was not touched and
the drill stays open. A day before, for the same finding, the model had written a patch that nobody needed.

Not seen yet: that the autopilot leaves this ticket alone for a day. The usual pause of 6 hours hides it until 16:12 UTC; tests cover it.

## Rollback

On the server, `/root/repair-already-right-20261226/roll.sh rollback-fixer | rollback-autopilot | rollback-conductor`, in this order.
Previous containers are kept, stopped, as `*-security-prev-*`.
