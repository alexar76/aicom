# mcpwatch added to HISTOR's observer cross-check, 2026-12-09

mcpwatch (https://www.mcpwatch.io ) asked in alexar76/histor#15 (9 December, 10:49 UTC) to be compared with HISTOR
every day. The owner said «Да, добавляй». All times are UTC.

## What was checked before adding

- Its file, https://www.mcpwatch.io/digests.jsonl : 32,753 rows, 8.6 MB, one row per registry name, the fields of
  `histor/docs/cross-check.md` (`name`, `endpoint`, `read_at`, `digest`, plus `extras` and `version`), every digest an
  SRI string, reads between 04:47:36 and 05:28:01 on 9 December.
- A trial with the repository's own tool, against the public API, with a list that held only this observer and
  `max_rows` 300 (`python -m histor.peers --config … --histor https://histor.modelmarket.dev --peer mcpwatch --method
  digest`, 18:20–18:25): part 45 of 121, 260 rows, 230 `agree`, 0 `disagree`, 1 `differ_numbers_only`, 2 `not_listed`,
  27 `histor_no_digest` (26 of them `robots-disallowed` in HISTOR). `trial-part-45-of-121.report.md`.

## What was changed

- `histor/deploy/peers.json`: a fifth entry (`method` digest, `window_hours` 24, `max_rows` 1000, 37 daily parts for
  a file of this size); `docs/cross-check*.md`, `README*.md`, the changelog and `tests/test_peers.py` follow. Main
  bc0f5279a.
- On the HISTOR host `/etc/histor/peers.json` was equal to main before the change and is the new file now
  (sha256 `a179fa52a68530c8…`). The previous file is `/etc/histor/peers.json.before-mcpwatch-20261209`. The installed
  check script was equal to main and was not touched. No image was switched and no service restarted.

## First run on the host

`histor-peers --peer mcpwatch`, started by hand as a one-off unit at 18:37:12, finished 18:50:10 (13 minutes),
published at https://histor.modelmarket.dev/datasets/peers/mcpwatch/2026-12-09/ and read back from outside
(`first-run-part-34-of-37.report.md` is that report):

| verdict | servers |
|---|---|
| agree | 770 |
| agree_other_revision | 1 |
| differ_numbers_only | 1 |
| disagree | 1 |
| histor_no_digest | 120 |
| not_listed | 3 |

896 rows, part 34 of 37. The disagreement is `io.github.pipeworx-io/south-africa-law`: a third digest between two of
HISTOR's reads. HISTOR's own status for the 120 servers without a digest: 96 `robots-disallowed`, 14 with a transport
HISTOR does not read, 5 protocol errors, 2 HTTP 403, and one each of 406, 451 and 500. So mcpwatch reads servers whose
robots.txt keeps HISTOR out; the reply in the issue asks about it.

From 10 December the entry runs with the others at 12:00 (`histor-peers.timer`).

## Way back

`cp -p /etc/histor/peers.json.before-mcpwatch-20261209 /etc/histor/peers.json` on the host and a revert of bc0f5279a.
The published folder `/var/lib/histor-datasets/peers/mcpwatch/` would stay and the index would stop listing it.

## Not done here

- The reply in the issue and the GitHub mirror of `histor`: colleague's task 208
  (`docs/distribution/colleague-tasks.md`), text in `PromoMaterials/outreach/histor-15-mcpwatch-2026-12-09/reply.md`.
- The issue's remark about an incomplete TLS chain was not reproduced (four certificates from both names; checked
  from factory-vps and from macOS); details in `PromoMaterials/outreach/outside-signals-2026-12-09.md`.
