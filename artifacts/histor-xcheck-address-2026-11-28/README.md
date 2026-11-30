# HISTOR cross-checks: an earlier read at the address the listing had then — rollout record, 2026-11-28

Owner, 28 Nov: «ну ты все что можешь доделай». Found while looking at the seven disagreements with CrawlCheck that had
no cause (`artifacts/observer-cross-checks-2026-11-28/recompute/other_address.md`): a change event of CrawlCheck's feed
carries the digest before the change with the time of that earlier read, but one address, the listing's at the time
of the event. Two listings moved between the two reads (com.evidentagents/reviews to `/mcp/check`,
com.odilelabs/gate to `/mcp/setup`), and our comparison set the earlier read beside the new address: two published
`disagree` rows. Nine reads of 7 to 28 Nov appeared under two addresses.

## Change (aicom main, `histor/histor/digest_xcheck.py`)

- A "before" row is marked `earlier` and left out when the feed holds that read as the "after" of its own event.
- An `earlier` row that does not agree at the address the event names is judged at the listing's other addresses:
  the ones HISTOR lists now (`/api/v1/servers?q=`) and the ones earlier versions named in the official registry
  (`/v0.1/servers/<name>/versions`; HISTOR's search leaves out an address a listing has left). A match is reported as
  `agree` or `agree_nearby` with `endpoint_then`. The registry not answering leaves the row as judged at its own address.
- Tests: 1,763 pass on SQLite (2,109 with PostgreSQL 18 before the registry lookup was added); ruff clean.

## Live

2026-11-28 20:23:33Z on the HISTOR host: `histor-histor:xcheck-address-20261128` =
`sha256:1404b676f90b8417582cf23aaffc3e51c535836d59aad436deb64e07a71b733e`, FROM `sha256:09a99a57…` (the other
session's card-compare image, live since 20:12:55Z) plus this one file. Only the tag `latest` moved; the app container
was not restarted and keeps running `09a99a57…` (the daily peer checks and the witness push start from the tag).
`/opt/histor/histor/digest_xcheck.py` updated. MOMUS stays bound to `09a99a57…`.

Checked inside the new image against the live API (`kit/check.py`): the earlier read of com.evidentagents/reviews
agrees at https://evidentagents.com/mcp, the one of com.odilelabs/gate at https://gate.odilelabs.com/mcp, and the
stackerscan row (a protocol-revision case) is still `disagree`. A first build without the registry lookup failed this
check on the second listing (its old address is delisted in HISTOR) and was not tagged.

Rollback: `/root/histor-xcheck-address-20261128/apply.sh rollback` (tag back to `09a99a57…`, the file in `/opt/histor`
restored). The next HISTOR image must be built FROM `latest` (`1404b676…`) or carry this file.

Not checked yet: the first scheduled run with it, 2026-11-29 12:02Z.
