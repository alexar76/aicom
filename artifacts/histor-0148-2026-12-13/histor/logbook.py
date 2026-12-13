"""Appending labels to the log, and signing tree heads over it.

A signed tree head (STH) is the log's promise: "the first N labels are exactly these, and their
Merkle root is R". Anyone who saved yesterday's head can ask for a consistency proof to today's
and check that nothing was removed or rewritten in between — without trusting HISTOR, only its
key. That is the property that makes this a log rather than a database with a website.

STH format (``histor.sth/v1``) — the signature is Ed25519 by the issuer ``did:key`` over the
RFC 8785 bytes of every other member:

    {"type": "histor.sth/v1", "log": <did>, "treeSize": N, "rootHash": <hex>,
     "timestamp": "...Z", "signature": {"alg": "Ed25519", "verificationMethod": ..., "value": <b64url>}}
"""

from __future__ import annotations

import base64
import json
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from awr import AwrError, SigningKey, canonical_sri, canonicalize, parse_did_key
from cryptography.exceptions import InvalidSignature

from histor import merkle
from histor.db import Tx
from histor.head_guard import HeadGuard, HeadGuardError
from histor.keys import write_head_marker
from histor.store import Store, dumps

STH_TYPE = "histor.sth/v1"
WAL_RECEIVER_ROLE = "histor_wal_receiver"
PENDING_DURABLE_STH = "pending_durable_sth"


class LogFrozen(RuntimeError):
    """The log has its successor leaf (histor-tlog/2 §3.4) and takes no more entries."""


class WalDurabilityError(RuntimeError):
    """The log's WAL has not been flushed by its off-host receiver."""


def require_durable_wal(tx: Tx, slot: str, *, wait_s: float = 3.0) -> None:
    # Called under the log append lock after reading the tree. Prior appends have
    # committed, and with synchronous_commit on (HISTOR never turns it off) a commit
    # record is flushed locally before the transaction becomes visible, so the local
    # flush position covers every commit this transaction can see. The insert position
    # was used until 2026-12-13: it also counts WAL of transactions that have not
    # committed, which is not flushed even here and cannot reach the receiver, so any
    # long uncommitted write (a crawl batch) made the wait time out and every remote
    # polling run since 2026-12-11 09:36 UTC failed before publishing.
    target = tx.one("SELECT pg_current_wal_flush_lsn()::text AS lsn")["lsn"]
    tx.execute("SET LOCAL stats_fetch_consistency TO none")
    deadline = time.monotonic() + wait_s
    while True:
        flushed = tx.one(
            "SELECT 1 FROM pg_replication_slots AS slot "
            "JOIN pg_stat_replication AS sender ON slot.active_pid = sender.pid "
            "WHERE slot.slot_name = ? AND slot.slot_type = 'physical' "
            "AND sender.usename = ? AND sender.state = 'streaming' AND sender.flush_lsn >= ?::pg_lsn",
            (slot, WAL_RECEIVER_ROLE, target),
        )
        if flushed is not None:
            return
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise WalDurabilityError(f"off-host WAL receiver {slot} has not flushed through {target}")
        time.sleep(min(0.1, remaining))


def utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def b64url_decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def verification_method(did: str) -> str:
    return f"{did}#{did.split(':')[-1]}"


def sign_document(key: SigningKey, body: dict[str, Any]) -> dict[str, Any]:
    """Sign every member of *body*; ``type`` inside the bytes stops cross-type replay."""
    if "type" not in body:
        raise ValueError("a signed HISTOR document must carry its type")
    signature = key.sign(canonicalize(body))
    return {**body, "signature": {"alg": "Ed25519", "verificationMethod": verification_method(key.did),
                                  "value": b64url(signature)}}


def verify_document(document: dict[str, Any], did: str, expected_type: str) -> bool:
    if not isinstance(document, dict) or document.get("type") != expected_type:
        return False
    sig = document.get("signature") or {}
    if not isinstance(sig, dict):
        return False
    body = {k: v for k, v in document.items() if k != "signature"}
    try:
        from histor.signing import strict_ed25519

        # The issuer's did:key is the issuer's own choice: strict, or a small-order did:key
        # would let anybody write documents "signed" by it.
        return strict_ed25519(parse_did_key(did), b64url_decode(str(sig.get("value", ""))),
                              canonicalize(body))
    except (InvalidSignature, AwrError, ValueError, TypeError):
        return False


class Logbook:
    def __init__(self, store: Store, key: SigningKey, marker_path: Path | None = None,
                 *, head_guard: HeadGuard | None = None, wal_durable_slot: str = "") -> None:
        self.store = store
        self.key = key
        self.marker_path = marker_path
        self.head_guard = head_guard
        self.wal_durable_slot = wal_durable_slot
        self._head_lock = threading.Lock()

    def append(self, tx: Tx, document: dict[str, Any], *, target_id: str | None) -> dict[str, Any]:
        """Append one secured label inside *tx*; returns the row as stored."""
        tx.lock_log()
        # A log whose successor leaf is in the tree is final (histor-tlog/2 §3.4): nothing goes after it.
        if tx.one("SELECT value FROM meta WHERE key='lineage_successor'") is not None:
            raise LogFrozen("this log has a successor leaf and appends nothing more")
        subject = document["credentialSubject"]
        detail = subject["mcpTrustLabel"] if "mcpTrustLabel" in subject else subject["historLineage"]
        index = Store.append_leaf(tx, merkle.leaf_hash(canonicalize(document)))
        row = {
            "id": document["id"],
            "target_id": target_id,
            "method": subject["method"]["id"],
            "verdict": subject["verdict"],
            "subject": subject["verifiedWork"]["digestSRI"],
            "observed_at": detail["observedAt"],
            "issued_at": document["validFrom"],
            "digest": canonical_sri(document),
            "leaf_index": index,
        }
        tx.execute(
            "INSERT INTO labels(id, target_id, method, verdict, subject, observed_at, issued_at, digest, leaf_index, body) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (*row.values(), dumps(document)),
        )
        return row

    def publish_sth(self, *, timestamp: str | None = None, check_existing: bool = False) -> dict[str, Any] | None:
        """Sign a head over the current tree if it grew. Returns the latest head either way."""
        # Keep marker replacement in publication order across the two observation lanes.
        with self._head_lock:
            return self._publish_sth(timestamp=timestamp, check_existing=check_existing)

    def _publish_sth(self, *, timestamp: str | None, check_existing: bool) -> dict[str, Any] | None:
        with self.store.db.transaction() as tx:
            tx.lock_log()
            pending = self._pending_sth(tx) if self.wal_durable_slot else None
            if pending is None:
                sth, grew = self._prepare_sth(tx, timestamp, check_existing)
                if not grew:
                    return sth
                assert sth is not None
                if self.wal_durable_slot:
                    Store.set_meta(tx, PENDING_DURABLE_STH, dumps(sth))
                else:
                    self._insert_sth(tx, sth)
            else:
                sth = pending
        if self.wal_durable_slot and not self._publish_pending_sth(sth):
            return sth  # another signer process committed the same staged head
        if self.marker_path is not None:
            # After the commit: the marker may lag the database, never lead it.
            write_head_marker(self.marker_path, sth["treeSize"], sth["rootHash"])
        return sth

    def _prepare_sth(
        self, tx: Tx, timestamp: str | None, check_existing: bool
    ) -> tuple[dict[str, Any] | None, bool]:
        size = Store.log_size(tx)
        last = tx.one("SELECT tree_size, body FROM sths ORDER BY tree_size DESC LIMIT 1")
        published_size = int(last["tree_size"]) if last else 0
        existing = json.loads(last["body"]) if last and published_size == size else None
        if (size == 0 or existing is not None) and not check_existing:
            return existing, False
        read = Store.reader(tx)
        root = merkle.tree_root(size, read)
        if self.wal_durable_slot and size and existing is None:
            require_durable_wal(tx, self.wal_durable_slot)
        if self.head_guard is not None:
            if check_existing and last:
                signed = json.loads(last["body"])
                if (published_size > size or signed["treeSize"] != published_size
                        or signed["rootHash"] != merkle.tree_root(published_size, read).hex()
                        or not verify_document(signed, self.key.did, STH_TYPE)):
                    raise HeadGuardError("the last signed head does not match the stored tree")
            self.head_guard.reserve(size, root, read, published_size=published_size)
        if size == 0 or existing is not None:
            return existing, False
        return sign_document(self.key, {
            "type": STH_TYPE,
            "log": self.key.did,
            "treeSize": size,
            "rootHash": root.hex(),
            "timestamp": timestamp or utcnow(),
        }), True

    @staticmethod
    def _pending_sth(tx: Tx) -> dict[str, Any] | None:
        row = tx.one("SELECT value FROM meta WHERE key=?", (PENDING_DURABLE_STH,))
        return json.loads(row["value"]) if row else None

    @staticmethod
    def _insert_sth(tx: Tx, sth: dict[str, Any]) -> None:
        tx.execute("INSERT INTO sths(tree_size, root, timestamp, body) VALUES(?, ?, ?, ?)",
                   (sth["treeSize"], sth["rootHash"], sth["timestamp"], dumps(sth)))

    def _publish_pending_sth(self, sth: dict[str, Any]) -> bool:
        # The signed head is in a separate committed transaction. Waiting on its WAL
        # before inserting into sths keeps the document hidden from public readers
        # until both the tree and the exact signed bytes exist off-host.
        with self.store.db.transaction() as tx:
            tx.lock_log()
            size = sth["treeSize"]
            published = tx.one("SELECT body FROM sths WHERE tree_size=?", (size,))
            if published is not None and json.loads(published["body"]) == sth:
                return False
            if published is not None or self._pending_sth(tx) != sth:
                raise HeadGuardError("the staged signed head changed before publication")

            last = tx.one("SELECT max(tree_size) AS size FROM sths")
            published_size = int(last["size"] or 0) if last else 0
            read = Store.reader(tx)
            if not (published_size < size <= Store.log_size(tx) and verify_document(sth, self.key.did, STH_TYPE)):
                raise HeadGuardError("the staged signed head cannot be published over this tree")
            root = merkle.tree_root(size, read)
            if root.hex() != sth["rootHash"]:
                raise HeadGuardError("the staged signed head does not match the stored tree")
            require_durable_wal(tx, self.wal_durable_slot)
            if self.head_guard is not None:
                self.head_guard.reserve(size, root, read, published_size=published_size)
            self._insert_sth(tx, sth)
            tx.execute("DELETE FROM meta WHERE key=?", (PENDING_DURABLE_STH,))
        return True

    # -- proofs ---------------------------------------------------------------------

    def inclusion(self, leaf_index: int, tree_size: int) -> list[str]:
        with self.store.db.read() as tx:
            if tree_size > Store.log_size(tx):
                raise ValueError("tree_size is larger than the log")
            return [h.hex() for h in merkle.inclusion_proof(leaf_index, tree_size, Store.reader(tx))]

    def consistency(self, first: int, second: int) -> list[str]:
        with self.store.db.read() as tx:
            if second > Store.log_size(tx):
                raise ValueError("second is larger than the log")
            return [h.hex() for h in merkle.consistency_proof(first, second, Store.reader(tx))]

    def root_at(self, tree_size: int) -> str:
        with self.store.db.read() as tx:
            return merkle.tree_root(tree_size, Store.reader(tx)).hex()
