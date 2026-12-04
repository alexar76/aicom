# HISTOR: revision_monitor.inspect_index restored — rollout 2026-12-02

The /check fix of the same day (`../histor-check-no-event-2026-12-02/`, main 03a82b9eb) removed `inspect_index`
together with `observe_tools`. `RevisionIngest.sync_one` calls it after the last envelope of a publisher's revision
index, so a pull of an index would have ended in AttributeError before the tree head was published. No test went
through `sync` over an index, so the suite (and the kit's tests) stayed green. Found by re-reading the whole diff
after the rollout.

Change (aicom main 3011dedc1): the function is back as it was; `tests/test_signed_revisions.py` has a test that pulls
an index by HTTP to its end and expects one forked-tip event. It fails without the function.

Rollout: overlay of `revision_monitor.py` on image 676a8f70. Tests in the new image: 5 passed, 3 skipped (Postgres
halves). Switched 18:22:27 UTC, image 3d17c550, tag `histor-histor:inspect-index-restore-20261202` (`switch.log`):
`inspect_index` importable in the running app, `/check` with a foreign list still gives the alert, count of
`revision-unsigned-digest` events 0 before and after.

Exposure between 18:14:52 and 18:22 UTC: none found. The ingest is `python -m histor` by hand, no timer runs it,
and the container log of that window has no AttributeError.

Also checked at 18:24 UTC: `check.py`, `revision_monitor.py`, `cards.py`, `crawler.py`, `store.py` in the running
container and in `/opt/histor/histor` equal main. Seven other files in the container are older than main
(`app.py`, `digest_xcheck.py`, `watch_paid.py`, `peers.py`, `__init__.py`, `__main__.py`, no `declare_cli.py`):
commits of 28 Nov - 2 Dec by other work, not rolled out here (main's `app.py` imports `bleach`, so it needs a full
image, not an overlay).

Rollback: `/root/histor-inspect-index-restore-20261202/switch.sh rollback` (back to 676a8f70, which lacks the
function — roll back further with `/root/histor-check-no-event-20261202/switch.sh rollback` to 11796f9f).
