# HISTOR: /check signs no event for a tool list a caller sends — rollout 2026-12-02

Finding of the source audit of 2026-12-02 (High). `POST /api/v1/check` with a tool list that no publisher-signed
revision covers called `revision_monitor.observe_tools`, which signed a `revision-unsigned-digest` security event.
The list comes from the caller, so anyone could put a signed "this server's tools are not the signed ones" event
about any server with a signed revision into HISTOR's public feeds and webhooks. Production held 0 such events
before the change (checked in the database at the switch).

Change (aicom main 03a82b9eb, `histor/check.py`, `histor/revision_monitor.py`): the caller still gets
`signedRevision.alerts: ["unsigned_digest"]`; nothing is recorded. `observe_tools` is removed. Nothing records an
event of this kind now: `record_unsigned_digest` stays for a comparison of HISTOR's own readings with the signed
revisions, which is not built.

Mistake in this change, found on the re-read the same evening: `inspect_index` (the forked-tip check, case e) was
removed together with `observe_tools`, and `RevisionIngest.sync_one` calls it. Production ran without it from
18:14:52 to 18:22 UTC. The revision ingest runs only by hand (no timer) and was not run in that time; the container
log has no AttributeError. Restored in main 3011dedc1, rollout `../histor-inspect-index-restore-2026-12-02/`.

Rollout: overlay of the two files on image 11796f9f. Tests in the new image: 11 passed, 8 skipped (the Postgres
halves, not run in the kit). Switched 18:14:52 UTC, image 676a8f70, tag `histor-histor:check-no-event-20261202`
(`switch.log`). After the switch one `/check` call for `io.github.alexar76/histor` with a list no revision signs:
`match=different`, `alerts=['unsigned_digest']`, count of `revision-unsigned-digest` events 0 before and 0 after.

Rollback: `/root/histor-check-no-event-20261202/switch.sh rollback` on the HISTOR host (back to 11796f9f); the two
files of `/opt/histor/histor/` as they were are in `opt-prev/` there.
