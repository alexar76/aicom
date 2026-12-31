# SCITT vectors of the 8 December fork, 26 December 2026

b7n0de (ietf-wg-scitt/examples#9, 25 December 20:40 UTC) answered our offer with "Yes, please": the two heads, the
witnessed checkpoint and one entry from each branch, laid out like `v1/` in #10. Owner, 26 December: «делай».

- The set is `histor/docs/incidents/2026-12-08/vectors/`: five cases, `check.py` (hashlib and `cryptography` only),
  `check_proofbundle.py`, README, SHA256SUMS, a page.
- `build.py` makes it from `source/` (84 tree nodes, one entry, the checkpoint at 4,458,657, the keys) and the kept
  evidence of `artifacts/histor-host-move-2026-12-08`. `source/` was read from the frozen log's database on histor-new
  with read-only queries by key. `build.py wanted` prints those queries.
- `crosscheck_histor.py` reads the result with HISTOR's own code, which shares nothing with `check.py`.

Checked: both roots at size 4,419,696 and the root at 4,419,348 come out as signed; all Ed25519 lines verify; `check.py`
5 of 5; second reading 55 facts, 0 differ; 237 altered copies (every hash of every valid proof, every size, the entry)
all noticed; the entry's own signature verifies (`awr`). proofbundle 7.0.0, the library of #10,
agrees on 78 facts of 78, run in gVisor on competing-lab over the archive downloaded from the site (owner: «запусти на
каком-нибудь нашем гипервизоре»); it does not cover the inclusion of the two entries kept only as leaf hashes.

Live since 26 December 04:58 UTC (owner: «размести их у нас»): https://histor.modelmarket.dev/datasets/log-fork-2026-12-08/vectors/
with the archive `log-fork-2026-12-08-vectors.tar.gz` (sha256 ec0fdb43…e570b3ec, the set without `index.html` and
`.gitattributes`), linked from the incident page. All 26 links of the two pages answer 200. The archive is only on the host
(`/var/lib/histor-datasets/log-fork-2026-12-08/vectors/`).

Found on the way: since the switch to log v2 on 20 December the incident page's link to the checkpoint at 4,458,657
answers 404 and its `check_witnessed.py` stops with HTTP 400, because both name the address v2 took over. Fixed here to
`https://logs.modelmarket.dev/log/v1/api/v1/log`. Live on histor-new since 26 December 04:54 UTC (owner: «Да, обнови»):
two files in `/var/lib/histor-datasets/log-fork-2026-12-08/`, equal to main. Checked from outside: the page, its five
guide pages and all 21 links answer 200, and the downloaded script says the log extends the witnessed checkpoint.
Previous files: `/root/log-fork-page-before-20261226` on histor-new.
