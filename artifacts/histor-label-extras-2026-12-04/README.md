# HISTOR labels carry the extras digest (MTL/1.3) — rollout 2026-12-04/05

Owner, 2026-12-04: «да, добавь хеш подсказок в подписанную запись; выкати на прод после этого». Asked for on the AAIF
Security & Privacy list the same day: HISTOR's witnessed log bound only the MTL/1 digest (name, description, schemas),
so a tool could switch `readOnlyHint` false → true with nothing in the log saying so
(`../amep-worked-example-2026-12-04/`).

## Change

- `histor/labels.py`: `PROFILE_REVISION` 1.3.0. Observation and continuity labels carry `toolSet.extras`
  (`{"profile": "mcp-tool-set-digest/1#8.1", "digestSRI": …}` or `{"…", "none": true}`) and evidence
  `{"kind": "mcp-tool-extras"}`; a continuity label carries the prior label's as `priorExtras` and its scope says
  whether they are equal. Verdicts unchanged (subject digests only). `DIGEST_RULES_REVISION` 1.2.0 is what package runs
  record, so 1.3 sends no declined package back to the sandbox.
- `histor/crawler.py`: the extras digest goes into labels when the log's extras scheme is rfc8785 (production since
  2026-11-13). `_settle_extras` runs before the continuity decision and returns the recorded change; a change that
  touches `annotations` gets a continuity label at that read. `_meta` and vendor members wait for the 20-hour interval.
- `histor/dataset.py`: the snapshot README says labels carry the digest since 2026-12-04.
- `awr/adoption/mcp-trust-label/PROFILE.md`: Revision 1.3 and §6.3. `histor/CHANGELOG.md` (Unreleased).
- Tests: `histor/tests/test_label_extras.py` (6, plus Postgres variants); three revision assertions follow 1.3.0. Full
  suite locally: exit 0. In the new image on the host: 53 passed, 33 skipped (Postgres variants).

## Rollout

Overlay of the three files on the running image `b08463a1` (steady-search-20261203), whose files were checked equal
to main's before the change. Server folder `/root/histor-label-extras-20261204`; `switch.sh build` built
`histor-histor:label-extras-20261204` and ran the tests in it (20:25 UTC).

The switch did not go at once: the daily crawl runs about 19:15 → 06:30 UTC and `switch.sh` refuses during it. A
transient unit on the host, `histor-label-extras-switch` (`switch_when_idle.sh`), checks every two minutes whether the
crawl, a witness push or the peer checks are running, and runs `switch.sh` once they are not (routes, ML-DSA key
file, running revision `1.3.0 1.2.0`; rollback on any failure). Started 2026-12-04 20:33 UTC; gives up after 18 hours.

After SWITCH-OK, from the Mac: `HISTOR_SSH="-J factory-vps root@<histor host>" MOMUS_SSH="admin-vps"
scripts/ops/histor-momus/rebind.sh` — before MOMUS's daily run (~03:25 UTC), or that run refuses to start.

## Rollback

`/root/histor-label-extras-20261204/switch.sh rollback` (back on b08463a1). Labels already issued under 1.3 stay in the
log; a 1.2 reader ignores the new members.

## Result (2026-12-05)

- **SWITCH-OK 06:09:15 UTC**, after the crawl ended: image `sha256:42755167…` (`histor-histor:label-extras-20261204`),
  tests in it 53 passed / 33 skipped, every route 200, running revision `1.3.0 1.2.0`, ML-DSA key file `32 600 65532`,
  `/opt/histor/histor` synced (`switch.log`). The unit finished and is inactive.
- **MOMUS rebound** ~09:15 UTC (`scripts/ops/histor-momus/rebind.sh`; image copied to admin-vps, `rebind` accepted).
- **Live check** 09:20 UTC: every label issued since carries `profileRevision` 1.3.0 and `toolSet.extras`. The first,
  `urn:uuid:82a2dbf0-93dc-448a-8c30-a71490bf7445` (continuity, pass, observed 06:09:46Z, leaf 4251580): its extras digest
  equals the one recomputed with mcp-tool-set-digest's reference implementation from the extras body HISTOR serves for
  that server, and the label is included in the cosigned checkpoint at tree size 4253596 (six witnesses:
  crawlcheck.io, krabbel.ct.ipng.ch, markovianprotocol.com, staging.witness.transparency.goog,
  witness.navigli.sunlight.geomys.org, witness.stagemole.eu). A continuity label with `priorExtras` appeared at
  leaf 4253891.
- Version: aimarket-histor 0.14.1 (code changed after 0.14.0 on PyPI); not published.
