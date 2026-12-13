"""``python -m histor witness-submit`` — get a log's checkpoint co-signed by witnesses.

One witness:

    python -m histor witness-submit --log https://histor.modelmarket.dev \\
        --witness https://witness.example [--state ~/.histor/witness-state.json] [--submit-to-log]

Several, from a file, each cosignature verified against the witness's own key before it is
kept (a witness answering with a line its key did not make is reported, never stored):

    python -m histor witness-submit --log https://histor.modelmarket.dev \\
        --witnesses-file /etc/histor/witnesses.json --state /var/lib/histor-witness/state.json \\
        --submit-to-log

``witnesses.json`` is ``[{"name": "...", "vkey": "<name>+<id>+<base64>", "url": "<prefix>"}]``;
``url`` is the witness's submission prefix — this command POSTs ``<url>/add-checkpoint``.
A witness that signs with more than one key lists the others under ``"vkeys": ["...", ...]``.
A key is an Ed25519 cosignature key (type 0x04) or an ML-DSA-44 one (type 0x06, needs the
``pqc`` extra); every line that verifies under a listed key is kept, a line under a key that is
not listed is dropped, and a line under a listed key that does not verify is a failure.

Works for any log that serves a C2SP checkpoint at ``<log>/checkpoint`` and RFC 9162
consistency proofs at ``<log>/api/v1/log/proof/consistency``, and for any witness that speaks
c2sp.org/tlog-witness. It keeps, per witness, the size that witness last co-signed (a 409
tells it), fetches the consistency proof from that size, posts ``old <size>`` + proof +
checkpoint, and prints the cosignature lines. With ``--submit-to-log`` the verified lines
are stored in the log (``POST /api/v1/log/cosignatures``, operator token from the named
environment variable), so the log serves its checkpoint with them on it.

A witness that also follows the log by itself (it reads ``<origin>/checkpoint`` and the tiles on its own
schedule) has moved on by the time a push arrives: the first request comes back 409 with the size it holds, and
only the second is cosigned. Two requests for every cosignature, and at least one such witness counts both
against the log's daily limit — at a push every 15 minutes it cosigned 49 pushes a day and refused 46, which is
49 x 2 + 46 = 144, its limit to the request. An entry may name ``"min_interval_s"``: the witness is then asked
no more often than that (the state file remembers when, key ``<url>#asked``), and a run that leaves it out says
so and is not a failure. A 409 that led to a second request is reported on stderr.

A witness that answers 429 (its per-log daily limit, the ``qpd`` the log was listed with) is left
alone for the time its ``Retry-After`` names, or six hours without one, and the state file remembers
until when (key ``<url>#retry-after``, Unix seconds). A limiter that counts refused requests never
recovers while a log keeps knocking at the limit, so knocking less is the only way back.

An entry may name ``"paused": "<why>"``: the witness stays in the file and is not asked, and each run says so
and why. It is for a witness that holds a checkpoint this log cannot extend: on 2026-12-08 a host move left one
witness, which follows the log by itself, with a checkpoint of a history the log then abandoned. Every push to it
came back 422 and failed the run, though six others cosigned. Sending it proofs it must reject helps nobody; its
operator has to reset what it stores, and the line is removed when that is done.

Exit status: 0 when every witness co-signed, had nothing new to sign, is rate-limiting this log or is paused,
1 when any witness refused otherwise or answered with something that does not verify, 2 on a usage
error.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sqlite3
import sys
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import httpx

from histor.checkpoint import (
    COSIGNER_TYPES,
    MLDSA44_TYPE,
    MLDSAUnavailable,
    NoteError,
    VerifierKey,
    mldsa44_available,
    parse_checkpoint_text,
    parse_note,
    parse_signature_line,
    verify_cosignature,
)

RATE_LIMIT_BACKOFF = 6 * 3600  # seconds, when a 429 names no Retry-After
RATE_LIMIT_BACKOFF_MAX = 24 * 3600


class RateLimited(Exception):
    """The witness answered 429; ``retry_after`` is in seconds."""

    def __init__(self, retry_after: int, text: str):
        super().__init__(text)
        self.retry_after = retry_after


class BudgetExhausted(Exception):
    """The local budget is exhausted before sending this request."""


@dataclass(frozen=True)
class RequestBudget:
    path: Path
    max_qpd: int

    def claim(self, origin: str, target_url: str) -> None:
        """Persist a request before dispatch, including retries and failed connections."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=15)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "CREATE TABLE IF NOT EXISTS requests "
                "(origin TEXT NOT NULL, target TEXT NOT NULL, sent REAL NOT NULL)"
            )
            db.execute("CREATE INDEX IF NOT EXISTS requests_by_target ON requests(origin, target, sent)")
            now = time.time()
            db.execute("DELETE FROM requests WHERE sent <= ?", (now - 86400,))
            used = db.execute(
                "SELECT count(*) FROM requests WHERE origin=? AND target=?", (origin, target_url)
            ).fetchone()[0]
            if used >= self.max_qpd:
                raise BudgetExhausted
            db.execute("INSERT INTO requests VALUES (?, ?, ?)", (origin, target_url, now))


def retry_after_seconds(value: str | None) -> int:
    """Delta-seconds form of Retry-After, bounded to [10 min, 24 h]; six hours when absent or unreadable."""
    try:
        seconds = int((value or "").strip())
    except ValueError:
        return RATE_LIMIT_BACKOFF
    return max(600, min(seconds, RATE_LIMIT_BACKOFF_MAX))


@dataclass(frozen=True)
class WitnessTarget:
    url: str
    name: str = ""
    vkeys: tuple[VerifierKey, ...] = ()
    min_interval: int = 0  # seconds between two requests to this witness; 0 = every run
    paused: str = ""  # why this witness is not asked at all; "" = it is asked

    def key_for(self, name: str, key_id: bytes) -> VerifierKey | None:
        return next((k for k in self.vkeys if k.name == name and k.key_id == key_id), None)


def load_witnesses(path: Path) -> list[WitnessTarget]:
    out = []
    for entry in json.loads(path.read_text(encoding="utf-8")):
        keys = []
        for text in [str(entry["vkey"]), *(str(v) for v in entry.get("vkeys") or [])]:
            key = VerifierKey.parse(text)
            if key.type_byte not in COSIGNER_TYPES:
                raise ValueError(f"{entry.get('name')}: a witness key is type 0x04 or 0x06, not 0x{key.type_byte:02x}")
            if key.type_byte == MLDSA44_TYPE and not mldsa44_available():
                raise MLDSAUnavailable(f"{key.name}: an ML-DSA-44 key needs dilithium-py (aimarket-histor[pqc])")
            if entry.get("name") and entry["name"] != key.name:
                raise ValueError(f"{entry['name']}: the vkey names {key.name}")
            if any(k.name == key.name and k.key_id == key.key_id for k in keys):
                raise ValueError(f"{key.name}: the same key twice")
            keys.append(key)
        interval = entry.get("min_interval_s", 0)
        if isinstance(interval, bool) or not isinstance(interval, int) or not 0 <= interval <= 86400:
            raise ValueError(f"{keys[0].name}: min_interval_s is a whole number of seconds, 0 to 86400")
        paused = entry.get("paused", "")
        if not isinstance(paused, str) or ("paused" in entry and not paused.strip()):
            raise ValueError(f"{keys[0].name}: paused is the reason, a non-empty text")
        out.append(WitnessTarget(url=str(entry["url"]).rstrip("/"), name=keys[0].name, vkeys=tuple(keys),
                                 min_interval=interval, paused=paused.strip()))
    return out


def submit_one(http: httpx.Client, log: str, note_text: str, target: WitnessTarget,
               old: int, *, budget: RequestBudget | None = None) -> tuple[int, list[str], str]:
    """Returns (new size the witness holds, cosignature lines to keep, problem or "")."""
    note = parse_note(note_text)
    cp = parse_checkpoint_text(note.text)
    if old > cp.tree_size:
        return old, [], ""  # the witness is ahead of this checkpoint: nothing to sign
    resp = None
    for attempt in range(2):
        proof: list[str] = []
        if 0 < old < cp.tree_size:
            r = http.get(f"{log}/api/v1/log/proof/consistency", params={"first": old, "second": cp.tree_size})
            r.raise_for_status()
            proof = [base64.b64encode(bytes.fromhex(h)).decode() for h in r.json()["proof"]]
        body = f"old {old}\n" + "".join(f"{h}\n" for h in proof) + "\n" + note_text
        if budget is not None:
            budget.claim(cp.origin, target.url)
        resp = http.post(f"{target.url}/add-checkpoint", content=body.encode(),
                         headers={"Content-Type": "text/plain; charset=utf-8"})
        if resp.status_code == 409 and attempt == 0:
            try:
                old = int(resp.text.strip() or "0")
            except ValueError:
                return old, [], f"409 without a size: {resp.text.strip()[:80]}"
            if old > cp.tree_size:
                return old, [], ""
            print(f"{target.name or target.url}: holds size {old}, not the size last sent; asked a second time",
                  file=sys.stderr)
            continue
        break
    assert resp is not None
    if resp.status_code == 429:
        raise RateLimited(retry_after_seconds(resp.headers.get("Retry-After")), resp.text.strip()[:160])
    if resp.status_code != 200:
        return old, [], f"{resp.status_code}: {resp.text.strip()[:160]}"
    kept, problems = [], []
    for line in (ln for ln in resp.text.split("\n") if ln):
        try:
            sig = parse_signature_line(line)
        except NoteError as exc:
            problems.append(f"unparseable line ({exc})")
            continue
        if target.vkeys:
            key = target.key_for(sig.name, sig.key_id)
            if key is None:
                continue  # a line under a key this file does not list: unknown keys are ignored
            if verify_cosignature(note.text, sig, key) is None:
                problems.append(f"a cosignature under the configured key {key.key_id.hex()} does not verify")
                continue
        kept.append(line)
    if target.vkeys and not kept and not problems:
        problems.append("no cosignature under a configured key")
    return cp.tree_size, kept, "; ".join(problems)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="histor witness-submit", description=__doc__.split("\n\n")[0])
    ap.add_argument("--log", required=True, help="log base URL")
    ap.add_argument("--witness", action="append", default=[], help="witness submission prefix (repeatable)")
    ap.add_argument("--witnesses-file", default="", help="JSON [{name, vkey, url}]; cosignatures are verified")
    ap.add_argument("--state", default="", help="JSON file remembering the size each witness last co-signed")
    ap.add_argument("--submit-to-log", action="store_true", help="store the cosignature lines in the log")
    ap.add_argument("--operator-token-env", default="HISTOR_OPERATOR_TOKEN")
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--budget-db", type=Path, help="persistent SQLite budget shared by scheduled and manual runs")
    ap.add_argument("--max-qpd", type=int, help="maximum add-checkpoint requests per witness in any 24 hours")
    args = ap.parse_args(argv)
    if (args.budget_db is None) != (args.max_qpd is None):
        ap.error("--budget-db and --max-qpd must be supplied together")
    if args.max_qpd is not None and not 1 <= args.max_qpd < 2**31:
        ap.error("--max-qpd must be between 1 and 2147483647")
    budget = RequestBudget(args.budget_db, args.max_qpd) if args.budget_db and args.max_qpd else None

    targets = [WitnessTarget(url=w.rstrip("/")) for w in args.witness]
    if args.witnesses_file:
        try:
            targets += load_witnesses(Path(args.witnesses_file))
        except MLDSAUnavailable as exc:
            print(str(exc), file=sys.stderr)
            return 2
    if not targets:
        print("name at least one witness (--witness or --witnesses-file)", file=sys.stderr)
        return 2
    token = ""
    if args.submit_to_log:
        token = os.environ.get(args.operator_token_env, "")
        if not token:
            print(f"{args.operator_token_env} is not set", file=sys.stderr)
            return 2

    log = args.log.rstrip("/")
    state_path = Path(args.state).expanduser() if args.state else None
    state = json.loads(state_path.read_text()) if state_path and state_path.is_file() else {}
    failed = False
    with httpx.Client(timeout=args.timeout, follow_redirects=False) as http:
        note_text = http.get(f"{log}/checkpoint").raise_for_status().text
        size = parse_checkpoint_text(parse_note(note_text).text).tree_size
        lines: list[str] = []
        for target in targets:
            label = target.name or target.url
            if target.paused:
                print(f"{label}: paused in the witnesses file ({target.paused}); not asked", file=sys.stderr)
                continue
            hold = f"{target.url}#retry-after"
            now = int(time.time())
            if int(state.get(hold, 0)) > now:
                print(f"{label}: rate-limited this log; not asked until "
                      f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(int(state[hold])))}", file=sys.stderr)
                continue
            state.pop(hold, None)
            asked = f"{target.url}#asked"
            # The timer fires with up to a minute of jitter, so "every second run" is a little under two periods.
            if target.min_interval and now - int(state.get(asked, 0)) < target.min_interval:
                print(f"{label}: asked {(now - int(state[asked])) // 60} min ago, at most every "
                      f"{target.min_interval // 60} min; left out of this run", file=sys.stderr)
                continue
            if target.min_interval:
                state[asked] = now
            try:
                new_size, kept, problem = submit_one(
                    http, log, note_text, target, int(state.get(target.url, 0)), budget=budget,
                )
            except BudgetExhausted:
                print(f"{label}: local 24-hour request budget exhausted", file=sys.stderr)
                continue
            except RateLimited as exc:
                state[hold] = now + exc.retry_after
                print(f"{label}: 429 ({exc}); not asked for {exc.retry_after // 60} min", file=sys.stderr)
                continue
            except (httpx.HTTPError, NoteError, ValueError) as exc:
                new_size, kept, problem = int(state.get(target.url, 0)), [], f"{type(exc).__name__}: {exc}"
            if problem:
                failed = True
                print(f"{label}: {problem}", file=sys.stderr)
            if kept:
                state[target.url] = new_size
                lines.extend(kept)
                print("".join(line + "\n" for line in kept), end="")
            elif not problem:
                state[target.url] = max(new_size, int(state.get(target.url, 0)))
        if state_path:
            state_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = state_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")
            tmp.replace(state_path)
        if args.submit_to_log and lines:
            resp = http.post(f"{log}/api/v1/log/cosignatures", json={"treeSize": size, "lines": lines[:16]},
                             headers={"X-Histor-Operator": token})
            if resp.status_code != 200:
                print(f"the log refused the cosignatures: {resp.status_code} {resp.text.strip()[:200]}", file=sys.stderr)
                return 1
            print(f"stored {resp.json().get('stored', 0)} cosignature line(s) at size {size}", file=sys.stderr)
    return 1 if failed else 0
