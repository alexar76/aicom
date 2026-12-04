# HISTOR /declared: the operator's own servers are marked — rollout 2026-12-03

Seen right after the pages went out: four of the twenty servers with a verified signed statement are
`dev.modelmarket/*`, published by HISTOR's operator, and the signed section listed them beside other publishers' with
nothing to tell them apart (the unsigned section and the publisher page already said so).

Change (aicom main b4bbb3385, `histor/pages.py`): the publisher's line says "published by HISTOR's operator", the
section says how many of the servers are its own, and the page's description counts the others.

Rollout: overlay of `pages.py` on image 1ad6ceb3. Tests in the new image (`tests/test_pages.py`): 10 passed,
7 skipped. Switched 13:28:29 UTC, image 18e89b8b, tag `histor-histor:declared-own-mark-20261203` (`switch.log`).

Rollback: `/root/histor-declared-own-mark-20261203/switch.sh rollback` (back to 1ad6ceb3).
