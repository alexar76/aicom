#!/usr/bin/env python3
"""Audit a peer's append-only log from its full published contents, then hand its checkpoint to HISTOR's witness.

Written for Canari (github.com/lanbass869-cell/canari, `canari-append-only-log/v1`), whose whole log is small and
public: `docs/log/log.jsonl` (entries), `heads.jsonl` (every signed tree head, never removed), `public_key.json`,
`checkpoint.txt` (the newest head as a c2sp.org/tlog-checkpoint signed note, with witness cosignatures).

What one run checks, without trusting the peer's own audit output:

1. every entry line is canonical JSON whose `seq` is its position;
2. every published head: its Ed25519 signature (`canari-tree-head/v1\\0` || canonical body), its root recomputed from
   the first `size` entries (RFC 9162), its `prev` = SHA-256 of the previous head's canonical body, sizes never shrink;
3. the signing key is the one pinned in the config (a new key is a failure, not an update);
4. the copy kept from the last run is a byte prefix of today's log and today's head list (nothing removed or rewritten);
5. the checkpoint: origin, the log's signed-note signature under the pinned vkey, size and root equal to the newest head;
   the witness cosignatures it carries are verified against the vkeys the peer lists (reported, not required).

If all of that holds, the checkpoint goes to HISTOR's witness (c2sp.org/tlog-witness `add-checkpoint`) with a
consistency proof computed here from the witness's last co-signed size. The witness re-verifies the signature and
the proof itself; this script only saves it work and refuses to submit after a failed audit.

Output, in --out (served publicly): report.json (the latest run), history.jsonl (one line per run),
checkpoint-cosigned.txt (the checkpoint with HISTOR's cosignature added, when the witness signed).
State, in --state: the last audited log.jsonl and heads.jsonl.

Exit status: 0 ok, 1 audit failure (nothing submitted), 2 could not fetch or witness refused.
Standard library plus `cryptography` (Ed25519). No secrets: the witness key stays inside HISTOR.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

MAX_FETCH = 32 * 1024 * 1024
HEAD_DOMAIN = b"canari-tree-head/v1\x00"
SIG_PREFIX = "— "  # signed-note signature lines start with an em dash and a space


class AuditError(Exception):
    pass


# -- RFC 9162 --------------------------------------------------------------------------------------------------

def leaf_hash(data: bytes) -> bytes:
    return hashlib.sha256(b"\x00" + data).digest()


def node_hash(left: bytes, right: bytes) -> bytes:
    return hashlib.sha256(b"\x01" + left + right).digest()


def _split(n: int) -> int:
    k = 1
    while k * 2 < n:
        k *= 2
    return k


class Tree:
    """Merkle tree hashes over a fixed list of leaf hashes, with memoised subtree roots."""

    def __init__(self, leaves: list[bytes]) -> None:
        self.leaves = leaves
        self._memo: dict[tuple[int, int], bytes] = {}

    def root(self, start: int, end: int) -> bytes:
        if end == start:
            return hashlib.sha256(b"").digest()
        if end - start == 1:
            return self.leaves[start]
        key = (start, end)
        if key not in self._memo:
            k = _split(end - start)
            self._memo[key] = node_hash(self.root(start, start + k), self.root(start + k, end))
        return self._memo[key]

    def consistency_proof(self, first: int, second: int) -> list[bytes]:
        """PROOF(m, D[n]), RFC 9162 section 2.1.4.1."""
        if not 0 < first <= second <= len(self.leaves):
            raise ValueError("need 0 < first <= second <= size")

        def sub(m: int, start: int, end: int, whole: bool) -> list[bytes]:
            n = end - start
            if m == n:
                return [] if whole else [self.root(start, end)]
            k = _split(n)
            if m <= k:
                return sub(m, start, start + k, whole) + [self.root(start + k, end)]
            return sub(m - k, start + k, end, False) + [self.root(start, start + k)]

        return sub(first, 0, second, True)


# -- signed notes (c2sp.org/signed-note, tlog-checkpoint, tlog-cosignature) -------------------------------------

def b64d(text: str) -> bytes:
    raw = base64.b64decode(text, validate=True)
    if base64.b64encode(raw).decode() != text:
        raise AuditError("non-canonical base64")
    return raw


def parse_vkey(vkey: str) -> tuple[str, bytes, int, bytes]:
    name, hex_id, b64 = vkey.split("+", 2)  # a key name holds no "+"; base64 may
    raw = b64d(b64)
    type_byte, public = raw[0], raw[1:]
    key_id = hashlib.sha256(name.encode() + b"\n" + bytes([type_byte]) + public).digest()[:4]
    if key_id.hex() != hex_id.lower():
        raise AuditError(f"vkey {name}: key id {hex_id} does not match the key")
    return name, key_id, type_byte, public


def parse_note(data: str) -> tuple[str, list[tuple[str, bytes]]]:
    split = data.find("\n\n")
    if split < 0:
        raise AuditError("checkpoint is not a signed note (no blank line)")
    text, rest = data[:split + 1], data[split + 2:]
    sigs = []
    for line in rest.split("\n"):
        if not line:
            continue
        if not line.startswith(SIG_PREFIX):
            raise AuditError("signature line does not start with an em dash")
        name, b64 = line[len(SIG_PREFIX):].rsplit(" ", 1)
        sigs.append((name, b64d(b64)))
    return text, sigs


def ed25519_ok(public: bytes, sig: bytes, message: bytes) -> bool:
    try:
        Ed25519PublicKey.from_public_bytes(public).verify(sig, message)
        return True
    except (InvalidSignature, ValueError):
        return False


def note_signature_ok(text: str, sigs: list[tuple[str, bytes]], vkey: str) -> bool:
    name, key_id, type_byte, public = parse_vkey(vkey)
    if type_byte != 0x01:
        raise AuditError("the log's vkey is not an Ed25519 note key (type 0x01)")
    for sname, raw in sigs:
        if sname == name and raw[:4] == key_id:
            return ed25519_ok(public, raw[4:], text.encode())
    return False


def cosignature_time(text: str, sigs: list[tuple[str, bytes]], vkey: str) -> int | None:
    """cosignature/v1: Ed25519 over 'cosignature/v1\\ntime <t>\\n' || note text; bytes = u64 time || sig."""
    name, key_id, type_byte, public = parse_vkey(vkey)
    if type_byte != 0x04:
        return None
    for sname, raw in sigs:
        if sname == name and raw[:4] == key_id and len(raw) == 4 + 8 + 64:
            ts = int.from_bytes(raw[4:12], "big")
            if ed25519_ok(public, raw[12:], f"cosignature/v1\ntime {ts}\n".encode() + text.encode()):
                return ts
    return None


# -- the peer log ------------------------------------------------------------------------------------------------

def canonical(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def split_lines(data: bytes, what: str) -> list[bytes]:
    if data and not data.endswith(b"\n"):
        raise AuditError(f"{what} does not end with a newline")
    return data.split(b"\n")[:-1] if data else []


def audit(cfg: dict, files: dict[str, bytes], previous: dict[str, bytes]) -> dict:
    out: dict = {"checks": []}

    def ok(name: str, detail: str = "") -> None:
        out["checks"].append({"check": name, "ok": True, **({"detail": detail} if detail else {})})

    entries = split_lines(files["log.jsonl"], "log.jsonl")
    for i, line in enumerate(entries):
        try:
            entry = json.loads(line)
        except ValueError as exc:
            raise AuditError(f"entry {i} is not JSON: {exc}") from None
        if entry.get("seq") != i:
            raise AuditError(f"entry {i} has seq {entry.get('seq')!r}")
        if canonical(entry) != line:
            raise AuditError(f"entry {i} is not canonical JSON")
    ok("entries", f"{len(entries)} canonical entries, seq = position")
    tree = Tree([leaf_hash(e) for e in entries])

    key = json.loads(files["public_key.json"])
    inner = key.get("key", key)  # docs/log/public_key.json nests the SSlib key under "key"; bundles do not
    keyid, public_hex = key.get("keyid"), inner.get("keyval", {}).get("public", "")
    if inner.get("keytype") != "ed25519" or len(public_hex) != 64:
        raise AuditError("public_key.json is not one Ed25519 key")
    if keyid != cfg["keyid"]:
        raise AuditError(f"public_key.json keyid {keyid} is not the pinned {cfg['keyid']}")
    public = bytes.fromhex(public_hex)
    if parse_vkey(cfg["vkey"])[3] != public:
        raise AuditError("public_key.json and the pinned checkpoint vkey are different keys")
    ok("key", f"keyid {keyid[:16]}… pinned; same key as vkey {cfg['vkey'].split('+')[1]}")

    head_lines = split_lines(files["heads.jsonl"], "heads.jsonl")
    heads = []
    prev_body = None
    last_size = 0
    for i, line in enumerate(head_lines):
        head = json.loads(line)
        body, sig = head["body"], head["signature"]
        if body.get("spec") != "canari-append-only-log/v1" or body.get("log_id") != cfg["log_id"]:
            raise AuditError(f"head {i}: spec or log_id differs")
        if sig.get("keyid") != keyid or sig.get("scheme") != "ed25519":
            raise AuditError(f"head {i}: signed by keyid {sig.get('keyid')}")
        if not ed25519_ok(public, bytes.fromhex(sig["sig"]), HEAD_DOMAIN + canonical(body)):
            raise AuditError(f"head {i} (size {body.get('size')}): signature does not verify")
        size = int(body["size"])
        if size < last_size:
            raise AuditError(f"head {i}: size {size} below the previous head's {last_size}")
        if size > len(entries):
            raise AuditError(f"head {i}: size {size} but the log has {len(entries)} entries")
        if tree.root(0, size).hex() != body["root"]:
            raise AuditError(f"head {i} (size {size}): root differs from the one recomputed from the entries")
        if "prev" in body and prev_body is None:
            raise AuditError(f"head {i} names a previous head that heads.jsonl does not hold (a head was removed)")
        if "prev" in body and body["prev"] != hashlib.sha256(canonical(prev_body)).hexdigest():
            raise AuditError(f"head {i}: prev is not the hash of head {i - 1}")
        if "prev" not in body and prev_body is not None and i > 0:
            out.setdefault("notes", []).append(f"head {i} (size {size}) has no prev")
        prev_body, last_size = body, size
        heads.append(body)
    if not heads:
        raise AuditError("no signed heads")
    newest = heads[-1]
    ok("heads", f"{len(heads)} signed heads verify; roots recomputed; prev chain holds; newest size {newest['size']}")
    if len(entries) > int(newest["size"]):
        out.setdefault("notes", []).append(
            f"{len(entries) - int(newest['size'])} entr{'y' if len(entries) - int(newest['size']) == 1 else 'ies'} "
            f"after the newest signed head (not yet signed)")

    for name in ("log.jsonl", "heads.jsonl"):
        old = previous.get(name)
        if old is not None and not files[name].startswith(old):
            raise AuditError(f"{name}: the copy from the last run is not a prefix of today's (history rewritten)")
    if previous:
        ok("prefix", f"last run's log ({len(split_lines(previous.get('log.jsonl', b''), 'log'))} entries) and heads "
                     f"are byte prefixes of today's")
    else:
        ok("prefix", "first run: nothing kept yet")

    text, sigs = parse_note(files["checkpoint.txt"].decode())
    lines = text.split("\n")
    if lines[0] != cfg["origin"]:
        raise AuditError(f"checkpoint origin {lines[0]!r} is not {cfg['origin']!r}")
    cp_size, cp_root = int(lines[1]), b64d(lines[2])
    if not note_signature_ok(text, sigs, cfg["vkey"]):
        raise AuditError("checkpoint: no valid signature by the pinned log key")
    if cp_size > len(entries) or tree.root(0, cp_size) != cp_root:
        raise AuditError(f"checkpoint size {cp_size}: root differs from the entries")
    if cp_size != int(newest["size"]):
        out.setdefault("notes", []).append(f"checkpoint size {cp_size} differs from newest head size {newest['size']}")
    witnesses = []
    for w in json.loads(files.get("witnesses.json", b"[]") or b"[]"):
        try:
            ts = cosignature_time(text, sigs, w["vkey"])
        except (AuditError, ValueError, KeyError):
            ts = None
        witnesses.append({"name": w.get("name"), "cosigned": ts is not None,
                          **({"time": datetime.fromtimestamp(ts, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")} if ts else {})})
    ok("checkpoint", f"origin, log signature, size {cp_size} and root match; "
                     f"{sum(w['cosigned'] for w in witnesses)} of {len(witnesses)} listed witnesses' cosignatures verify")
    out.update({"entries": len(entries), "newest_head": newest, "checkpoint": {"size": cp_size, "root": cp_root.hex()},
                "witnesses": witnesses})
    out["_tree"], out["_note"] = tree, files["checkpoint.txt"].decode()
    return out


# -- witness -----------------------------------------------------------------------------------------------------

def request_body(note: str, tree: Tree, cp_size: int, old: int) -> str:
    """tlog-witness add-checkpoint: 'old <n>', the consistency proof from n (base64 lines), a blank line, the note."""
    proof = tree.consistency_proof(old, cp_size) if 0 < old < cp_size else []
    return f"old {old}\n" + "".join(base64.b64encode(p).decode() + "\n" for p in proof) + "\n" + note


def submit(witness_url: str, note: str, tree: Tree, cp_size: int, old: int, timeout: float = 30) -> tuple[int, str]:
    body = request_body(note, tree, cp_size, old)
    req = urllib.request.Request(f"{witness_url.rstrip('/')}/add-checkpoint", data=body.encode(), method="POST",
                                 headers={"Content-Type": "text/plain; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(65536).decode()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(65536).decode(errors="replace")


def witness_round(witness_url: str, note: str, tree: Tree, cp_size: int, state: Path) -> dict:
    size_file = state / "witness-size"
    old = int(size_file.read_text().strip()) if size_file.is_file() else 0
    for _ in range(2):
        status, body = submit(witness_url, note, tree, cp_size, old)
        if status == 409 and body.strip().isdigit():
            old = int(body.strip())  # the witness's own size wins; one retry with a proof from there
            continue
        break
    result = {"status": status, "old": old}
    if status == 200:
        size_file.write_text(f"{cp_size}\n")
        result["cosignature"] = body.strip()
    else:
        result["error"] = body.strip()[:500]
    return result


# -- run ---------------------------------------------------------------------------------------------------------

def fetch(url: str, timeout: float = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "histor-peer-log-witness/1 (+https://histor.modelmarket.dev)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read(MAX_FETCH + 1)
    if len(data) > MAX_FETCH:
        raise AuditError(f"{url} is larger than {MAX_FETCH} bytes")
    return data


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--state", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--no-submit", action="store_true", help="audit only; do not call the witness")
    args = ap.parse_args(argv)
    cfg = json.loads(args.config.read_text())
    started = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    report: dict = {"log": cfg["origin"], "source": cfg["base_url"], "run_at": started,
                    "spec": "histor-peer-log-witness/1", "witness": cfg.get("witness_name")}
    code = 0
    try:
        files = {name: fetch(f"{cfg['base_url'].rstrip('/')}/{name}")
                 for name in ("log.jsonl", "heads.jsonl", "public_key.json", "checkpoint.txt", "witnesses.json")}
        previous = {n: (args.state / n).read_bytes() for n in ("log.jsonl", "heads.jsonl") if (args.state / n).is_file()}
        result = audit(cfg, files, previous)
        tree, note = result.pop("_tree"), result.pop("_note")
        report.update(result, ok=True)
        for name in ("log.jsonl", "heads.jsonl"):
            write_atomic(args.state / name, files[name])
        if not args.no_submit and cfg.get("witness_url"):
            w = witness_round(cfg["witness_url"], note, tree, result["checkpoint"]["size"], args.state)
            report["histor_witness"] = w
            if w["status"] == 200:
                write_atomic(args.out / "checkpoint-cosigned.txt", (note.rstrip("\n") + "\n" + w["cosignature"] + "\n").encode())
            else:
                code = 2
    except AuditError as exc:
        report.update(ok=False, failure=str(exc))
        code = 1
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError) as exc:
        report.update(ok=False, failure=f"could not complete the run: {type(exc).__name__}: {exc}")
        code = 2
    data = json.dumps(report, indent=1, ensure_ascii=False).encode() + b"\n"
    write_atomic(args.out / "report.json", data)
    with open(args.out / "history.jsonl", "ab") as fh:
        fh.write(json.dumps({k: report.get(k) for k in ("run_at", "ok", "failure", "entries", "checkpoint")}
                            | {"witness_status": (report.get("histor_witness") or {}).get("status")},
                            ensure_ascii=False).encode() + b"\n")
    print(data.decode(), end="")
    return code


if __name__ == "__main__":
    sys.exit(main())
