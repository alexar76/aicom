"""Log lineage (histor-tlog/2 §3.4): the leaf that names a log's successor and the leaf that names its predecessor.

On 2026-12-08 the public log forked: two hosts signed different histories under one origin and key. Its
successor, ``logs.modelmarket.dev/log/v2``, starts a separate history under a new origin and key. The two
histories are tied together by two leaves, each signed by its own log's key and proven like any label:

- ``successor``: the last leaf of the old log. It names the successor's origin and verifier keys and carries a
  checkpoint the successor signed. Once it is in the tree the log appends nothing more (``Logbook.append``
  refuses), so the head over it is the old log's final head.
- ``predecessor``: a leaf of the successor. It carries the predecessor's final checkpoint with the witness
  cosignatures that were verified on it, so a reader of the new log can find, and check, where the old one ended.

Both are AWR/2 ``VerificationVerdict`` credentials, like the labels, so the served document, the leaf hash, the
proofs and the tiles work unchanged. They are not MTL/1 labels: the type ``HistorLogLineage`` and the
``historLineage`` member say so, and they carry no target.

Usage, inside the log's own container (it needs the log's key and database):

    histor lineage successor   --checkpoint FILE --log-vkey VKEY [--log-vkey VKEY2]
    histor lineage predecessor --checkpoint FILE --log-vkey VKEY --witnesses FILE --min-cosigners N

``--checkpoint`` is a signed note in a file (``-`` = stdin); fetch it yourself and look at it first.
Add ``--dry-run`` to check everything and print the document without appending it.

A successor also imports, once, what the predecessor held about each server when it was frozen, from the
predecessor's signed final snapshot (``histor.lineage_view`` reads it into the summaries):

    histor lineage import-predecessor-servers --snapshot DIR --log-did DID [--dry-run]

``DIR`` holds the snapshot's ``manifest.json`` and ``servers.jsonl.gz``. The manifest must verify under ``DID`` (the
predecessor log's did:key), name this log's origin as its successor, and give the digest of ``servers.jsonl.gz``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from awr import SigningKey, issue_verification_verdict

from histor.checkpoint import (
    Checkpoint,
    Note,
    NoteError,
    VerifierKey,
    b64,
    parse_checkpoint_text,
    parse_note,
    verify_cosignature,
    verify_log_signature,
)
from histor.labels import ISSUER_NAME

SUCCESSOR = "urn:histor:tlog:2:method:successor-log"
PREDECESSOR = "urn:histor:tlog:2:method:predecessor-log"
METHODS = {SUCCESSOR: "successor", PREDECESSOR: "predecessor"}
NAMES = {SUCCESSOR: "histor-tlog/2 successor log", PREDECESSOR: "histor-tlog/2 predecessor log"}
LINEAGE_TYPE = "HistorLogLineage"
# The meta rows that make each leaf one of a kind; the successor row also freezes the log (Logbook.append).
META = {SUCCESSOR: "lineage_successor", PREDECESSOR: "lineage_predecessor"}

SCOPE = {
    SUCCESSOR: (
        "This log appends nothing after this leaf: the head over it is its final head. Its history continues in "
        "the log named by log.origin, under the verifier keys in log.vkeys; checkpoint is a head that log signed "
        "when this leaf was issued, verified with log.vkeys[0]. Entries already in this log stay as they are "
        "and keep their proofs."
    ),
    PREDECESSOR: (
        "This log continues the log named by log.origin, which ended at checkpoint: its log signature was "
        "verified with log.vkeys[0], and each witness in cosigners had a cosignature on it that verified under a "
        "key this log's operator configured. This log does not contain the predecessor's entries; they stay in "
        "the predecessor and keep its proofs."
    ),
}


class LineageError(ValueError):
    pass


def utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class VerifiedCheckpoint:
    note: Note
    checkpoint: Checkpoint
    log_vkeys: tuple[str, ...]
    cosigners: tuple[dict[str, Any], ...]


def verify_checkpoint(note_text: str, log_vkeys: list[str], witness_vkeys: list[str] = (), *,
                      min_cosigners: int = 0) -> VerifiedCheckpoint:
    """Check a signed checkpoint of another log: its Ed25519 log signature under ``log_vkeys[0]`` and the
    cosignatures of the configured witnesses. A configured witness whose line does not verify is an error,
    not a silent skip; a line under a key nobody configured is ignored, as signed-note says."""
    try:
        note = parse_note(note_text)
        cp = parse_checkpoint_text(note.text)
        keys = [VerifierKey.parse(v) for v in log_vkeys]
        witnesses = [VerifierKey.parse(v) for v in witness_vkeys]
    except NoteError as exc:
        raise LineageError(str(exc)) from exc
    if not keys:
        raise LineageError("name the log's Ed25519 vkey")
    if any(k.name != cp.origin for k in keys):
        raise LineageError(f"a log vkey is not named {cp.origin}")
    if not verify_log_signature(note, keys[0]):
        raise LineageError(f"no valid signature of {cp.origin} under the first log vkey")
    if any(w.name == cp.origin for w in witnesses):
        raise LineageError("the log is not its own witness")
    cosigners: list[dict[str, Any]] = []
    for line in note.signatures:
        key = next((w for w in witnesses if w.name == line.name and w.key_id == line.key_id), None)
        if key is None:
            continue
        when = verify_cosignature(note.text, line, key)
        if when is None:
            raise LineageError(f"the cosignature of {line.name} ({line.key_id.hex()}) does not verify")
        cosigners.append({"name": key.name, "keyId": key.key_id.hex(), "keyType": key.type_byte,
                          "time": datetime.fromtimestamp(when, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")})
    names = {c["name"] for c in cosigners}
    if len(names) < min_cosigners:
        raise LineageError(f"{len(names)} witness(es) cosigned, {min_cosigners} required")
    return VerifiedCheckpoint(note, cp, tuple(log_vkeys), tuple(cosigners))


def text_sri(text: str) -> str:
    return "sha256-" + b64(hashlib.sha256(text.encode()).digest())


def lineage_document(key: SigningKey, method: str, other: VerifiedCheckpoint, *, issued_at: str) -> dict[str, Any]:
    cp = other.checkpoint
    detail: dict[str, Any] = {
        "relation": METHODS[method],
        "observedAt": issued_at,
        "log": {"origin": cp.origin, "vkeys": list(other.log_vkeys)},
        "checkpoint": {"treeSize": cp.tree_size, "rootHash": b64(cp.root), "note": other.note.render()},
        "scope": SCOPE[method],
    }
    if method == PREDECESSOR:
        detail["cosigners"] = list(other.cosigners)
    return issue_verification_verdict(
        {
            # The subject is the other log's checkpoint body (origin, size, root), whatever lines sign it.
            "verifiedWork": {"id": f"https://{cp.origin}", "digestSRI": text_sri(other.note.text)},
            "verdict": "pass",
            "method": {"id": method, "name": NAMES[method]},
            "evidence": [{"kind": "tlog-checkpoint", "digestSRI": text_sri(other.note.render())}],
            "historLineage": detail,
        },
        key,
        valid_from=issued_at,
        created=issued_at,
        issuer_name=ISSUER_NAME,
        extra_types=[LINEAGE_TYPE],
    )


def record(services: Any, method: str, other: VerifiedCheckpoint, *, issued_at: str | None = None,
           dry_run: bool = False) -> dict[str, Any]:
    """Append the lineage leaf and sign a head over it. One of each kind per log; the successor leaf is the
    log's last."""
    issued_at = issued_at or utcnow()
    store, logbook = services.store, services.logbook
    own = services.settings.checkpoint_origin if getattr(services, "settings", None) else None
    if own and other.checkpoint.origin == own:
        raise LineageError("a log is not its own predecessor or successor")
    doc = lineage_document(services.key, method, other, issued_at=issued_at)
    if dry_run:
        return {"dryRun": True, "document": doc}
    with store.db.transaction() as tx:
        tx.lock_log()
        if tx.one("SELECT value FROM meta WHERE key=?", (META[method],)) is not None:
            raise LineageError(f"this log already has its {METHODS[method]} leaf")
        row = logbook.append(tx, doc, target_id=None)
        store.set_meta(tx, META[method], json.dumps({"id": doc["id"], "leafIndex": row["leaf_index"],
                                                     "origin": other.checkpoint.origin}))
    head = logbook.publish_sth()
    return {"id": doc["id"], "leafIndex": row["leaf_index"], "digest": row["digest"],
            "treeSize": (head or {}).get("treeSize")}


def _witness_vkeys(path: str | None) -> list[str]:
    if not path:
        return []
    data = json.loads(Path(path).read_text())
    return [e["vkey"] if isinstance(e, dict) else str(e) for e in data]


DATASET_TYPE = "histor.dataset/v1"


def predecessor_server_rows(snapshot: Path, log_did: str, own_origin: str | None) -> tuple[dict[str, Any], Any]:
    """Check the predecessor's final snapshot and return (manifest, rows). Rows are read lazily from the verified
    file: one per server the predecessor ever pinned."""
    import gzip

    from histor.logbook import verify_document

    manifest = json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("log") != log_did or not verify_document(manifest, log_did, DATASET_TYPE):
        raise LineageError("the snapshot manifest does not verify under the predecessor's key")
    successor = ((manifest.get("lineage") or {}).get("successor") or {})
    if not successor:
        raise LineageError("the snapshot is not a final one: its manifest names no successor")
    if own_origin and successor.get("origin") != own_origin:
        raise LineageError(f"the snapshot names {successor.get('origin')!r} as successor, not this log")
    entry = (manifest.get("files") or {}).get("servers.jsonl.gz") or {}
    path = snapshot / "servers.jsonl.gz"
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    if not entry.get("sha256") or h.hexdigest() != entry["sha256"]:
        raise LineageError("servers.jsonl.gz does not match the digest in the manifest")

    def rows() -> Any:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                if not d.get("firstPinned") or not d.get("id"):
                    continue
                yield {"target_id": d["id"], "first_pinned": d["firstPinned"],
                       "unchanged_since": d.get("unchangedSince"), "toolset": d.get("toolSetDigest"),
                       "tool_count": d.get("toolCount"), "changes": d.get("changes"),
                       "last_observed": d.get("lastObserved")}

    return manifest, rows


def import_predecessor_servers(services: Any, snapshot: Path, log_did: str, *, dry_run: bool = False) -> dict[str, Any]:
    store = services.store
    raw = store.get_meta(META[PREDECESSOR])
    if not raw:
        raise LineageError("this log has no predecessor leaf")
    try:
        recorded_origin = json.loads(raw).get("origin")
    except (TypeError, ValueError, AttributeError):
        recorded_origin = None
    own = services.settings.checkpoint_origin if getattr(services, "settings", None) else None
    manifest, rows = predecessor_server_rows(snapshot, log_did, own)
    if not isinstance(manifest.get("treeHead"), dict) or manifest["treeHead"].get("treeSize") is None:
        raise LineageError("the snapshot manifest has no tree head")
    summary = {"log": log_did, "treeSize": manifest["treeHead"]["treeSize"], "createdAt": manifest.get("createdAt"),
               "servers": manifest["files"]["servers.jsonl.gz"]["sha256"], "predecessorOrigin": recorded_origin}
    if dry_run:
        return {"dryRun": True, **summary, "rows": sum(1 for _ in rows())}
    try:
        n = store.import_predecessor_servers(rows(), json.dumps({**summary, "importedAt": utcnow()}))
    except ValueError as exc:
        raise LineageError(str(exc)) from exc
    return {**summary, "rows": n}


def main(services: Any, argv: list[str]) -> int:
    if argv[:1] == ["import-predecessor-servers"]:
        q = argparse.ArgumentParser(prog="histor lineage import-predecessor-servers")
        q.add_argument("--snapshot", required=True, help="directory with manifest.json and servers.jsonl.gz")
        q.add_argument("--log-did", required=True, help="the predecessor log's did:key")
        q.add_argument("--dry-run", action="store_true")
        b = q.parse_args(argv[1:])
        try:
            out = import_predecessor_servers(services, Path(b.snapshot), b.log_did, dry_run=b.dry_run)
        except LineageError as exc:
            print(f"refused: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0
    p = argparse.ArgumentParser(prog="histor lineage", description=__doc__.split("\n\n")[0])
    p.add_argument("relation", choices=["successor", "predecessor"])
    p.add_argument("--checkpoint", required=True, help="signed note file, - for stdin")
    p.add_argument("--log-vkey", action="append", required=True, help="the other log's vkey; the first is Ed25519")
    p.add_argument("--witnesses", help="JSON list of witness vkeys (strings or {vkey})")
    p.add_argument("--min-cosigners", type=int, default=0)
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    method = SUCCESSOR if a.relation == "successor" else PREDECESSOR
    note = sys.stdin.read() if a.checkpoint == "-" else Path(a.checkpoint).read_text()
    if method == PREDECESSOR and a.min_cosigners < 1:
        print("a predecessor leaf needs --witnesses and --min-cosigners of at least 1", file=sys.stderr)
        return 2
    try:
        other = verify_checkpoint(note, a.log_vkey, _witness_vkeys(a.witnesses), min_cosigners=a.min_cosigners)
        out = record(services, method, other, dry_run=a.dry_run)
    except LineageError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0
