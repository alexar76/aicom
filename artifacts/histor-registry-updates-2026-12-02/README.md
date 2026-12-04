# HISTOR: registry versions taken within the hour — rollout 2026-12-02

Why: HISTOR lists registry entries once a day (harvest 2026-12-01 19:08–19:14 UTC). Homo Universalis published
fifteen new versions with signed addon-declaration statements at 19:25 UTC, and HISTOR's pages showed the old
versions and no statement. The hourly registry mirror had the entries; nothing applied them to the listed targets.

Change (aicom main b05800a47): `Crawler.refresh_declarations` first applies mirror entries updated after the harvest
that last listed their target (`_take_registry_updates`): version, title, declared sets, signed statement.

Rollout: overlay of `crawler.py` and `store.py` on the image production ran (0d1137d3, the security overlay of
f80d7ee4a made by another session at 06:01 UTC). Tests in the new image: 24 passed, 13 skipped. Switched
06:16:56 UTC, image 7c25667f, tag `histor-histor:registry-updates-20261202`; every checked route 200 (`switch.log`).

Rollback: `/root/histor-registry-updates-20261202/switch.sh rollback` on the HISTOR host (back to 0d1137d3);
`/opt/histor/histor/{crawler,store}.py` as they were are in `opt-prev/` there.
