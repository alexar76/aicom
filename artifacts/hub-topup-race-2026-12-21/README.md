# Hub: racing top-up redemptions failed with "database is locked" on SQLite (fixed in 3.26.2, 2026-12-21)

Owner, 2026-12-21: «Исправляй». Found through the hub mirror's CI, which had been red since the mirror of
10:04 UTC.

## What failed

`tests/test_topup.py::TestExclusivity::test_racing_redemptions_credit_once`: ten requests redeem one top-up payment at
once. On Linux one of them raised `sqlite3.OperationalError: database is locked` from `TopupStore.begin`
(`db_backend.returning_one` → `SQLiteBackend.execute`), in about 3.7 s for the whole test, so not after the 10 s busy
timeout. macOS never showed it: 4574 passed there on the same tree.

Before the fix, mirror tree `109b127` (hub 3.26.0), python:3.12-slim (Python 3.12.15, SQLite 3.46.1) under gVisor on
competing-lab (`race.tsv`, `run_race.sh`): the single test failed 12 of 30 runs, the whole `test_topup.py` 2 of 5.

## Cause

Measured with `racedbg.py`, a pytest plugin that wraps `SQLiteBackend.execute` and prints, at the failure, the
extended error name and the statement that ran before on the same connection (`dbg.sh`, `dbg.tsv`: 8 of 12 runs
failed; `logs/dbg.1.log`):

    RACEDBG error=database is locked name=SQLITE_BUSY_SNAPSHOT in_tx_before_rollback=True
      failing: UPDATE credit_topup_quotes SET status = ?, tx_hash = ?, redeeming_since = ? WHERE nonce = ? AND ...
      previous: SELECT * FROM credit_topup_quotes WHERE nonce = ?
      previous returned rows=True finished=False rows_read=0

The names were SQLITE_BUSY_SNAPSHOT and SQLITE_BUSY, and the statement before the failing write was a SELECT whose
rows had not been fetched yet.

All request threads share one `sqlite3.Connection`. `Connection.execute` steps a SELECT to its first row and leaves
the statement open until its rows run out or its cursor goes away, and the lock is released between a thread's
`execute()` and its `fetchone()`. An open statement is an open read transaction with the snapshot it started on. In
that gap another thread runs its write on the same connection. If any other connection has committed since the read
began (`claim_unique`, the payment store and the crawler use their own connections), SQLite will not turn the stale
read into a write and says so at once: the busy timeout does not apply to a reader that asks to become a writer.

It needs three things to line up within one read, which is why it showed only where system calls are slow. The fault
is not specific to top-ups: any write on the shared connection could hit it.

In the failing case nothing was credited twice. `begin` fails before any claim is made, so the quote stays open and
the next call redeems it; a failure inside `ledger.deposit` rolls that transaction back and the quote is finished by
the next call after the stale window (`test_a_redemption_interrupted_after_its_claims_is_finished_by_the_next`).
This is from reading the code; the failing runs raised before the test's balance assertions.

## Fix

`aimarket_hub/db_backend.py`: `SQLiteBackend.execute` reads the rows of a statement that returns rows before it
releases the lock (`_finished`, `_FinishedSQLiteCursor`), so no statement of a read stays on the connection. The
caller gets the same rows from a detached cursor with `fetchone`/`fetchmany`/`fetchall`, iteration, `description`,
`rowcount` and `lastrowid`. Statements without rows keep the live cursor. PostgreSQL is untouched: its `execute`
already detached the rows of a read.

`tests/test_sqlite_read_leaves_no_open_statement.py`: six tests, single-threaded and deterministic. Four of them fail
on the old code on macOS as well (a second connection commits between a read and a write on the shared one).

Hub 3.26.2: `__init__`, `pyproject.toml`, `uv.lock`, `server.json`, notes in `docs/release-3.26.0.md`.

## Proof

| Where | What | Result |
|---|---|---|
| Linux kit, old code | race test × 30; `test_topup.py` × 5 | 12 failed; 2 failed |
| Linux kit, fixed `db_backend.py` | race test × 60; `test_topup.py` × 10 (`fixed.sh`, `fixed.tsv`) | 0 failed; 0 failed |
| Linux kit, fixed | whole suite, the CI's selection | 4560 passed, 118 skipped, exit 0 (19 min 53 s) |
| macOS, main + fix, 3.26.2 | whole suite | 4579 passed, 68 skipped, exit 0 |

`backend 1` in `fixed.tsv` is not the fix: my upload from macOS left two `._*` AppleDouble files in the kit, and
`test_db_backend.py` reads every file under the package. They were removed and the test passed in the whole-suite run.

The Linux runs used the mirror's tree (3.26.0) with the fixed `db_backend.py` and the new test file, not main's
3.26.2 tree; `db_backend.py`, `topup.py` and `test_topup.py` were byte-identical between the two before the fix.

## Not done

- (Done later the same day: 3.26.2 was rolled to all six hubs at 16:26–16:31 UTC on the owner's word, see
  `artifacts/hub-3262-sqlite-read-2026-12-21/README.md`.) When this record was written no hub was rolled. The apex hub and the
  others on SQLite are the ones it concerns; its log had no "database is locked" line since the restart of 21 Dec.
- PyPI has 3.26.0. The 3.26.1 package another session prepared (`artifacts/pypi-release-2026-12-21/`) is now behind
  main; 3.26.2 is not built.
- The GitHub mirror of `aimarket-hub` still has the old code; its CI stays red until it is mirrored from this commit
  or later (colleague task §234).
- GitHub's own CI log was not read (it needs a login): that the mirror failed on this test is inferred from the same
  tree failing the same way on Linux.

## Left on competing-lab

Nothing. The kit `/root/hubci-kit-20261221` (this session's: mirror clone, pip cache, logs) and the container
`hubci-fix` were removed at 15:30 UTC after the runs; the scripts and results are in this folder. To repeat: clone
the mirror, mount it at `/work/hub` in `python:3.12-slim` under `--runtime=runsc`, and run `run_race.sh`.
