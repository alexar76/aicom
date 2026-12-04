# HISTOR: registry entries applied right after the mirror sync — rollout 2026-12-03

Why: a registry version reached HISTOR's pages only through two hourly steps, the mirror sync and then the next
declaration read. Homo Universalis published 1.14.1 at 13:44 UTC on 2026-12-02; HISTOR read the new tool list from
the endpoint at 14:11 and took the 1.14.1 listings and signed statements at 15:29. Since the 2026-12-02 18:22 restart
both steps started in the same tick as parallel threads, so the read could take its updates before the sync had
stored them, and those waited another hour.

Change (aicom 795327f8b): when a sync stores entries, the scheduler calls `Crawler.take_registry_updates()` right
after it, under the declaration-read lock. No migration, no setting, no new meta key.

Rollout: overlay of `service.py` and `crawler.py` on the image production ran (5bb6a289,
`sync-targets-batches-20261203`, rolled by another session at 10:17 UTC from main 6ddf16feb; this kit was rebuilt on
it after the first attempt refused because the base had changed). Tests in the new image: 42 passed, 28 skipped
(Postgres halves). Switched 10:22:55 UTC, image 12301d60, tag `histor-histor:registry-after-sync-20261203`; every
checked route 200 (`switch.log`).

Live check: first sync after the start, 10:23:01 UTC, stored 25 entries; one second later the log says
"registry updates taken after the sync: 137".

Rollback: `/root/histor-registry-after-sync-20261203/switch.sh rollback` on the HISTOR host (back to 5bb6a289), then
restore `/opt/histor/histor/{service,crawler}.py` from aicom 6ddf16feb.
