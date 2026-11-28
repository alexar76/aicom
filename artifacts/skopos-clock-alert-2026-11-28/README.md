# The alerter pages when a host's clock is off — LIVE 2026-11-28 12:14Z

**Why.** On 28 Nov the HISTOR host was found 15.9 s behind: its provider answers NTP from one public server only
(time.cloudflare.com), not the configured default, and systemd-timesyncd had run 11 days without a reply. Fixed the
same day (`../histor-mldsa44-2026-11-28/README.md`, "Host clock"). Nothing had watched for it. Owner: «Да, добавь».

**What.** SKOPOS already compares, on every agent report (about every 5 minutes), the time the host stamped on the
report with its own clock, and stores the difference per agent (`node_credentials.clock_skew_s`). Nothing read it.

- `skopos/skopos/security/export.py`: the export's agent list carries `clock_skew_s` beside `last_seen_at`.
- `scripts/ecosystem_alert.py`: `host_clock[<host>]` per reporting host, failing above `CLOCK_SKEW_MAX_S` = 5 s
  (three days of the drift that host had); wording in English and Russian. Two consecutive failing polls page, as
  for every check. No agent on any host was changed.
- Tests: `tests/test_ecosystem_alert.py` 221 passed, `skopos/tests/test_node_push.py` 48 passed. main 604f05a99.

**Rollout (skopos-vps, `/root/skopos-clock-20261128`, kit in `kit/`).**

- SKOPOS: one-file overlay `aicom-security:metis-skopos-clock-20261128` FROM the running
  `…cachectl-20261126` (the live `export.py` was main's before the change, `79c75050…`; no file changed inside the
  container); `rollout_container.py metis-skopos`, 12:14:30–12:14:40Z, healthy, no env name dropped. Rollback:
  `cd /root/skopos-clock-20261128 && python3 rollout_container.py metis-skopos --rollback` (previous container
  `metis-skopos-security-prev-1795868070629435258`).
- Alerter: `/usr/local/lib/aicom-alert/ecosystem_alert.py` replaced (previous copy
  `/root/skopos-clock-20261128/ecosystem_alert.prev.py`, `4e3fc173…`; new `b05b6b12…`).

**Checks.** `--dry-run`: 144 of 147 checks ok, nine more than before (the three failing are the disks of oracle,
attested and pingblip, open for days). The nine: every host 0 or 1 s from SKOPOS's clock. With the limit set to 0 in
a one-off read of the live export (`clockproof.py`, no state written, nothing sent) the three hosts at 1 s fail and
the message names the host. A host more than 900 s off is refused by SKOPOS altogether and pages as "stopped
reporting", as before.
