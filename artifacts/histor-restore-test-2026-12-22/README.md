# HISTOR's off-host backup restored and checked, 2026-12-22

Owner: «проверь восстановление базы из копии … не на прод». Archive `files-2026-12-22T024831Z` (night of 22 December) from the
primary repository on attested, restored on the owner's Mac into a throwaway `postgres:16-alpine` container without a
network. No production database was written to. 17:36–18:57 UTC.

| | original log (frozen 20 December) | log v2 |
|---|---|---|
| dump, SHA-256 against `snapshot.json` | 19,567,242,045 bytes, equal | 664,113,147 bytes, equal |
| `psql` with `ON_ERROR_STOP=1` | no errors, 63 min (while downloading) | no errors, 2 min |
| labels in the copy | 5,503,187 (live: 5,503,187) | 203,812 |
| leaves recomputed from the labels | all equal | all equal |
| newest head, root rebuilt from the leaves | 5,503,829, equal; Ed25519 valid | 203,812, equal; Ed25519 valid |
| against the live log | the same checkpoint root | consistency proof 203,812 → 256,615 valid |

Structure of the original log's database: 43 tables, 66 indexes (none invalid), 27 migrations and the column list equal to
production. Row counts agree with production's statistics.

642 positions have no label and 30 tree nodes had to be taken as stored rather than recomputed. That is the known loss
of 8 December (`artifacts/histor-host-move-2026-12-08/`), the same on production, not damage in the backup.

**Time.** One stream from the HISTOR host to the Mac gave about 0.5 MB/s; ten parallel 64 MB pieces gave about 6 MB/s. A
restore onto a server would mostly wait for `psql` and the indexes.

**Not tested:** starting HISTOR on the restored data, the key archives (`histor-data.tar`, `histor-log-v2-data.tar`), and the
second copy on my-vps. The archive was decrypted on the HISTOR host; the passphrase copy kept by the owner outside the
servers was compared by hash with the host's (result in the commit message), not used.

`verify_restored_log.py SIZE ROOT` (env `CONTAINER`, `DB`) is the check; `pull_pieces.py` the parallel download.
Cleaned up: the container and its volume, the temporary pieces and unit on the HISTOR host. The downloaded archive (19 GB) is
left for the owner to delete.
