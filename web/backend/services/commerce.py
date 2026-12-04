from __future__ import annotations

import contextlib
import functools
import logging
import os
import random
import re
import secrets
import sqlite3
import string
import tempfile
import threading
import time
import uuid
import zipfile
from pathlib import Path
from typing import Optional

from passlib.context import CryptContext

from core.jwt_tokens import decode_hs256_optional, encode_hs256
from core.logging_utils import log_suppressed
from core.public_site_url import resolve_public_site_url
from web.backend.services.payment_claim import canonical_tx_hash

# SQL twin of payment_claim.canonical_tx_hash: 0x/0X-prefixed or bare 64-hex EVM hashes
# become lowercase 0x-hex, anything else (Solana) is compared byte for byte.
_TX_ID_SQL = """CASE WHEN length(tx_hash) = 66 AND substr(tx_hash,1,2) IN ('0x','0X')
    AND substr(tx_hash,3) NOT GLOB '*[^0-9a-fA-F]*' THEN lower(tx_hash)
    WHEN length(tx_hash) = 64 AND tx_hash NOT GLOB '*[^0-9a-fA-F]*' THEN '0x' || lower(tx_hash)
    ELSE tx_hash END"""
_CANONICAL_TX_INDEX = "idx_orders_canonical_tx_v2"
# The first canonical index missed bare-hex aliases; v2 covers everything it did.
_SUPERSEDED_TX_INDEX = "idx_orders_canonical_tx_unique"

logger = logging.getLogger(__name__)
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")


class TxHashAlreadyUsedError(ValueError):
    """On-chain tx_hash is already bound to a different payment/order."""

    def __init__(self, tx_hash: str, existing_payment_id: str):
        self.tx_hash = tx_hash
        self.existing_payment_id = existing_payment_id
        super().__init__(f"tx_hash {tx_hash!r} already used by payment {existing_payment_id!r}")


_MIN_JWT_SECRET_LEN = 32
_DEV_JWT_SECRET_CACHE: str | None = None  # process-stable dev/CI fallback


def _prod_mode() -> bool:
    try:
        from security.prod_startup_guard import is_production_mode

        return is_production_mode()
    except Exception:
        return os.environ.get("AIFACTORY_PROD", "").strip() == "1"


def _resolve_customer_jwt_secret() -> str:
    """Resolve the customer JWT signing secret.

    Precedence: ``CUSTOMER_JWT_SECRET`` env → persisted key file → generated key.

    Production (``AIFACTORY_PROD=1``) fails CLOSED: the secret MUST be configured
    and at least ``_MIN_JWT_SECRET_LEN`` chars. Previously a missing secret fell
    back to ``sha256(os.urandom(32))`` computed on EVERY access (the ``jwt_secret``
    property re-reads each time) — so tokens were signed with an ephemeral,
    per-call key that could never be verified, and a misconfigured prod hub would
    silently ship broken/insecure customer auth instead of refusing to start.
    """
    global _DEV_JWT_SECRET_CACHE
    from core.paths import customer_jwt_secret_path

    env = os.environ.get("CUSTOMER_JWT_SECRET", "").strip()
    if env:
        if _prod_mode() and len(env) < _MIN_JWT_SECRET_LEN:
            raise RuntimeError(
                f"CUSTOMER_JWT_SECRET is too weak ({len(env)} chars); "
                f"require >= {_MIN_JWT_SECRET_LEN} characters in production"
            )
        return env

    p = Path(str(customer_jwt_secret_path()))
    if p.is_file():
        stored = p.read_text().strip()
        if stored:
            if _prod_mode() and len(stored) < _MIN_JWT_SECRET_LEN:
                raise RuntimeError(
                    "Persisted customer JWT signing key is too weak; require >=32 characters in production"
                )
            return stored

    if _prod_mode():
        raise RuntimeError(
            "CUSTOMER_JWT_SECRET is not set and no persisted key file exists — "
            "refusing to sign customer tokens with an ephemeral key in production. "
            "Set CUSTOMER_JWT_SECRET or provision the key file via the entrypoint."
        )

    # Dev/CI only: generate ONCE and persist so the secret is stable across
    # accesses and process restarts (the property re-reads on every call).
    if _DEV_JWT_SECRET_CACHE:
        return _DEV_JWT_SECRET_CACHE
    generated = secrets.token_hex(32)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(generated)
        try:
            os.chmod(p, 0o600)
        except OSError:
            pass
    except OSError:
        pass
    _DEV_JWT_SECRET_CACHE = generated
    return generated


class _LockedSqliteConnection:
    """Serialize access to a shared sqlite3 connection across ASGI worker threads."""

    def __init__(self, conn: sqlite3.Connection, lock: threading.RLock):
        self._conn = conn
        self._lock = lock

    def execute(self, *args, **kwargs):
        with self._lock:
            return self._conn.execute(*args, **kwargs)

    def executemany(self, *args, **kwargs):
        with self._lock:
            return self._conn.executemany(*args, **kwargs)

    def commit(self):
        with self._lock:
            return self._conn.commit()

    def rollback(self):
        with self._lock:
            return self._conn.rollback()

    def close(self):
        with self._lock:
            return self._conn.close()

    def cursor(self, *args, **kwargs):
        with self._lock:
            return self._conn.cursor(*args, **kwargs)

    def __getattr__(self, name: str):
        return getattr(self._conn, name)



def _atomic(method):
    """Run a multi-statement CommerceService writer as one unit on the shared connection.

    Every statement already takes ``_db_lock``, but a writer made of several statements
    did not hold it between them. Another request could then commit this one's first
    statements before its last ran, or pass the same check-then-write (a monthly run
    limit, a webhook's "already processed") in between. On an exception the uncommitted
    tail is rolled back, so the next request's commit cannot persist half a write.
    """
    @functools.wraps(method)
    def run(self, *args, **kwargs):
        with self._db_lock:
            try:
                return method(self, *args, **kwargs)
            except BaseException:
                with contextlib.suppress(sqlite3.Error):
                    if self.conn.in_transaction:
                        self.conn.rollback()
                raise
    return run


class CommerceService:
    """Persistent commerce primitives: customers, licenses, and downloads."""

    def __init__(self, base_dir: str | Path | None = None):
        from core.paths import store_dir

        preferred_base = Path(base_dir) if base_dir else store_dir()
        fallback_base = Path(os.environ.get("AIFACTORY_DATA_DIR", "./data")) / "store"
        try:
            preferred_base.mkdir(parents=True, exist_ok=True)
            self.base = preferred_base
        except Exception:
            fallback_base.mkdir(parents=True, exist_ok=True)
            self.base = fallback_base
        self.db_path = self.base / "commerce.db"
        self._conn: sqlite3.Connection | None = None
        self._db_lock = threading.RLock()
        self._locked_conn: _LockedSqliteConnection | None = None
        self.downloads_dir = self.base / "downloads"
        self.downloads_dir.mkdir(parents=True, exist_ok=True)
        self.jwt_algorithm = "HS256"
        self.jwt_expiry_seconds = 60 * 60 * 24 * 7  # 7 days
        self._init_db()
        self._migrate_legacy_json()

    @property
    def jwt_secret(self) -> str:
        """Re-read env each access so tests and CI can set CUSTOMER_JWT_SECRET per case."""
        return _resolve_customer_jwt_secret()

    def _data_root_for_artifacts(self) -> Path:
        """Root directory containing `store/` and `code/` (matches pipeline output layout)."""
        env = os.environ.get("AIFACTORY_DATA_DIR", "").strip()
        if env:
            return Path(env)
        if self.base.name == "store":
            return self.base.parent
        return Path("./data")

    @property
    def conn(self) -> _LockedSqliteConnection:
        if self._locked_conn is None:
            # Starlette TestClient (and some ASGI workers) invoke sync route code from a
            # thread pool — allow reuse across threads for this embedded commerce DB.
            raw = sqlite3.connect(str(self.db_path), check_same_thread=False, timeout=30.0)
            raw.row_factory = sqlite3.Row
            try:
                raw.execute("PRAGMA journal_mode=WAL")
                raw.execute("PRAGMA busy_timeout=5000")
            except sqlite3.Error:
                pass
            self._conn = raw
            self._locked_conn = _LockedSqliteConnection(raw, self._db_lock)
        return self._locked_conn

    def _init_db(self) -> None:
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS customers (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                plan TEXT NOT NULL DEFAULT 'free',
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            )
            """
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS customer_usage (
                customer_id TEXT NOT NULL,
                period_ym TEXT NOT NULL,
                runs_count INTEGER NOT NULL DEFAULT 0,
                updated_at REAL NOT NULL,
                PRIMARY KEY (customer_id, period_ym)
            )
            """
        )
        # Lightweight migration for older DBs.
        try:
            cols = [r["name"] for r in self.conn.execute("PRAGMA table_info(customers)").fetchall()]
            if "plan" not in cols:
                self.conn.execute("ALTER TABLE customers ADD COLUMN plan TEXT NOT NULL DEFAULT 'free'")
        except Exception as _suppressed_exc:
            log_suppressed(logger, "non-fatal (web/backend/services/commerce.py)", exc_info=_suppressed_exc)
        try:
            order_cols = [r["name"] for r in self.conn.execute("PRAGMA table_info(orders)").fetchall()]
            if "referral_source" not in order_cols:
                self.conn.execute("ALTER TABLE orders ADD COLUMN referral_source TEXT")
        except Exception as _suppressed_exc:
            log_suppressed(logger, "non-fatal (web/backend/services/commerce.py)", exc_info=_suppressed_exc)
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                customer_email TEXT NOT NULL,
                payment_id TEXT NOT NULL UNIQUE,
                product_id TEXT NOT NULL,
                amount REAL NOT NULL,
                currency TEXT NOT NULL,
                tx_hash TEXT NOT NULL,
                referral_source TEXT,
                status TEXT NOT NULL,
                license_key TEXT NOT NULL,
                created_at REAL NOT NULL
            )
            """
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS customer_referrals (
                customer_id TEXT PRIMARY KEY,
                referral_code TEXT NOT NULL UNIQUE,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            )
            """
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS licenses (
                license_key TEXT PRIMARY KEY,
                order_id TEXT NOT NULL,
                customer_id TEXT NOT NULL,
                product_id TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at REAL NOT NULL
            )
            """
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS stripe_checkout_sessions (
                session_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                customer_email TEXT NOT NULL,
                target_plan TEXT NOT NULL,
                amount_total INTEGER NOT NULL,
                currency TEXT NOT NULL,
                status TEXT NOT NULL,
                payment_status TEXT NOT NULL,
                idempotency_key TEXT,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            )
            """
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS stripe_webhook_events (
                event_id TEXT PRIMARY KEY,
                event_type TEXT NOT NULL,
                session_id TEXT,
                processed_at REAL NOT NULL
            )
            """
        )
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_orders_customer_id ON orders(customer_id)")
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_orders_created_at ON orders(created_at DESC)")
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_orders_referral_source ON orders(referral_source)")
        self.conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_orders_tx_hash_unique
            ON orders(tx_hash)
            WHERE tx_hash IS NOT NULL AND tx_hash != ''
            """
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_stripe_sessions_customer_id ON stripe_checkout_sessions(customer_id)"
        )
        self._ensure_stripe_payment_intent_column()
        self._ensure_canonical_tx_index()
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS customer_demo_notes (
                id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL DEFAULT '',
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            )
            """
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_customer_demo_notes_customer ON customer_demo_notes(customer_id)"
        )
        # Customer JWTs live 7 days; logging out has to end one, not only ask the client.
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS revoked_customer_tokens (jti TEXT PRIMARY KEY, exp REAL NOT NULL)"
        )
        self.conn.commit()

    def _ensure_canonical_tx_index(self) -> None:
        """Reject tx aliases in the database itself, without letting old rows stop startup.

        A database written before this index can already hold two orders for one
        transfer (a case or 0x alias the older indexes allowed). CREATE UNIQUE INDEX
        then fails, and because every API module builds a CommerceService at import,
        raising here would take the whole backend down, not just payments. Such rows
        need an operator to reconcile them, not deletion: report every duplicate and
        keep serving. New aliases are still refused by the canonical lookup in
        create_order_and_license and by the shared transfer claim every door takes.
        """
        try:
            self.conn.execute(
                f"CREATE UNIQUE INDEX IF NOT EXISTS {_CANONICAL_TX_INDEX} "
                f"ON orders(({_TX_ID_SQL})) WHERE tx_hash IS NOT NULL AND tx_hash != ''"
            )
        except sqlite3.IntegrityError:
            duplicates = self.duplicate_tx_orders()
            logger.error(
                "commerce.db holds %d transfer(s) claimed by more than one order, so the "
                "canonical tx index could not be created; reconcile these orders: %s",
                len(duplicates), duplicates,
            )
            return
        self.conn.execute(f"DROP INDEX IF EXISTS {_SUPERSEDED_TX_INDEX}")

    def duplicate_tx_orders(self) -> list[dict]:
        """Transfers that more than one order claims, keyed by canonical tx hash."""
        rows = self.conn.execute(
            f"SELECT ({_TX_ID_SQL}) AS tx, group_concat(payment_id, ',') AS payments "
            f"FROM orders WHERE tx_hash IS NOT NULL AND tx_hash != '' "
            f"GROUP BY ({_TX_ID_SQL}) HAVING count(*) > 1"
        ).fetchall()
        return [{"tx_hash": r["tx"], "payment_ids": sorted(str(r["payments"]).split(","))}
                for r in rows]

    def _migrate_legacy_json(self) -> None:
        customers_file = self.base / "customers.json"
        orders_file = self.base / "orders.json"
        licenses_file = self.base / "licenses.json"
        try:
            existing = self.conn.execute("SELECT COUNT(*) AS cnt FROM customers").fetchone()["cnt"]
            if existing > 0:
                return
            if customers_file.exists():
                import json

                with open(customers_file, "r") as f:
                    customers = json.load(f)
                for email, c in customers.items():
                    self.conn.execute(
                        """
                        INSERT OR REPLACE INTO customers (id, email, password_hash, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            c.get("id"),
                            email,
                            c.get("password_hash", ""),
                            float(c.get("created_at") or time.time()),
                            float(c.get("updated_at") or time.time()),
                        ),
                    )
            if orders_file.exists():
                import json

                with open(orders_file, "r") as f:
                    orders = json.load(f)
                for o in orders.values():
                    self.conn.execute(
                        """
                        INSERT OR REPLACE INTO orders
                        (id, customer_id, customer_email, payment_id, product_id, amount, currency, tx_hash, referral_source, status, license_key, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            o.get("id"),
                            o.get("customer_id"),
                            o.get("customer_email", ""),
                            o.get("payment_id"),
                            o.get("product_id"),
                            float(o.get("amount") or 0),
                            o.get("currency", ""),
                            o.get("tx_hash", ""),
                            o.get("referral_source"),
                            o.get("status", "paid"),
                            o.get("license_key", ""),
                            float(o.get("created_at") or time.time()),
                        ),
                    )
            if licenses_file.exists():
                import json

                with open(licenses_file, "r") as f:
                    licenses = json.load(f)
                for lic in licenses.values():
                    self.conn.execute(
                        """
                        INSERT OR REPLACE INTO licenses
                        (license_key, order_id, customer_id, product_id, status, created_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            lic.get("license_key"),
                            lic.get("order_id"),
                            lic.get("customer_id"),
                            lic.get("product_id"),
                            lic.get("status", "active"),
                            float(lic.get("created_at") or time.time()),
                        ),
                    )
            self.conn.commit()
        except Exception:
            # Migration is best-effort; service must remain operational.
            self.conn.rollback()

    def _norm_email(self, email: str) -> str:
        return email.strip().lower()

    @_atomic
    def register_customer(self, email: str, password: str) -> dict:
        email = self._norm_email(email)
        existing = self.conn.execute("SELECT id FROM customers WHERE email = ?", (email,)).fetchone()
        if existing is not None:
            raise ValueError("Customer with this email already exists")
        customer_id = f"cust-{uuid.uuid4().hex[:12]}"
        now = time.time()
        self.conn.execute(
            """
            INSERT INTO customers (id, email, password_hash, plan, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (customer_id, email, pwd_context.hash(password), "free", now, now),
        )
        self.conn.commit()
        return {"id": customer_id, "email": email, "plan": "free", "created_at": now}

    def authenticate_customer(self, email: str, password: str) -> Optional[dict]:
        email = self._norm_email(email)
        customer = self.conn.execute(
            "SELECT id, email, password_hash, plan FROM customers WHERE email = ?",
            (email,),
        ).fetchone()
        if customer is None:
            return None
        if not pwd_context.verify(password, customer["password_hash"]):
            return None
        return {"id": customer["id"], "email": customer["email"], "plan": customer["plan"] or "free"}

    def create_token(self, customer_id: str, email: str) -> str:
        profile = self.get_customer(customer_id)
        plan = (profile or {}).get("plan") or "free"
        now = int(time.time())
        payload = {
            "sub": customer_id,
            "email": email,
            "plan": plan,
            "iat": now,
            "exp": now + self.jwt_expiry_seconds,
            "jti": uuid.uuid4().hex[:16],
        }
        return encode_hs256(payload, self.jwt_secret, algorithm=self.jwt_algorithm)

    def get_customer(self, customer_id: str) -> Optional[dict]:
        row = self.conn.execute(
            "SELECT id, email, plan, created_at, updated_at FROM customers WHERE id = ?",
            (customer_id,),
        ).fetchone()
        return dict(row) if row else None

    @_atomic
    def set_customer_plan(self, customer_id: str, plan: str) -> bool:
        plan_norm = (plan or "free").strip().lower()
        if plan_norm not in {"free", "maker", "studio", "enterprise"}:
            return False
        now = time.time()
        cur = self.conn.execute(
            "UPDATE customers SET plan = ?, updated_at = ? WHERE id = ?",
            (plan_norm, now, customer_id),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def get_customer_by_email(self, email: str) -> Optional[dict]:
        email = self._norm_email(email)
        row = self.conn.execute(
            "SELECT id, email, plan, created_at, updated_at FROM customers WHERE email = ?",
            (email,),
        ).fetchone()
        return dict(row) if row else None

    def _generate_referral_code(self, email: str) -> str:
        seed = "".join(ch for ch in email.lower() if ch.isalnum())[:10] or "creator"
        suffix = "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(6))
        return f"af-{seed}-{suffix}"[:32]

    @_atomic
    def get_or_create_referral_code(self, customer_id: str, customer_email: str) -> str:
        existing = self.conn.execute(
            "SELECT referral_code FROM customer_referrals WHERE customer_id = ?",
            (customer_id,),
        ).fetchone()
        if existing is not None:
            return str(existing["referral_code"])
        now = time.time()
        for _ in range(16):
            code = self._generate_referral_code(customer_email)
            taken = self.conn.execute(
                "SELECT customer_id FROM customer_referrals WHERE referral_code = ?",
                (code,),
            ).fetchone()
            if taken is None:
                self.conn.execute(
                    """
                    INSERT INTO customer_referrals (customer_id, referral_code, created_at, updated_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (customer_id, code, now, now),
                )
                self.conn.commit()
                return code
        fallback = f"af-{customer_id[-8:]}"
        self.conn.execute(
            """
            INSERT OR REPLACE INTO customer_referrals (customer_id, referral_code, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            """,
            (customer_id, fallback, now, now),
        )
        self.conn.commit()
        return fallback

    def get_referral_stats(self, customer_id: str, customer_email: str) -> dict:
        code = self.get_or_create_referral_code(customer_id, customer_email)
        row = self.conn.execute(
            """
            SELECT COUNT(*) AS conversions, COALESCE(SUM(amount), 0) AS revenue
            FROM orders
            WHERE referral_source = ?
            """,
            (code,),
        ).fetchone()
        conversions = int(row["conversions"]) if row and row["conversions"] is not None else 0
        revenue = float(row["revenue"]) if row and row["revenue"] is not None else 0.0
        return {
            "referral_code": code,
            "conversions": conversions,
            "attributed_revenue": round(revenue, 2),
            "share_link": f"{resolve_public_site_url()}/?ref={code}",
        }

    @_atomic
    def save_stripe_checkout_session(
        self,
        session_id: str,
        customer_id: str,
        customer_email: str,
        target_plan: str,
        amount_total: int,
        currency: str,
        status: str,
        payment_status: str,
        idempotency_key: str | None = None,
    ) -> None:
        now = time.time()
        self.conn.execute(
            """
            INSERT INTO stripe_checkout_sessions
            (session_id, customer_id, customer_email, target_plan, amount_total, currency, status, payment_status, idempotency_key, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO NOTHING
            """,
            (
                session_id,
                customer_id,
                self._norm_email(customer_email),
                (target_plan or "maker").strip().lower(),
                int(amount_total),
                (currency or "usd").strip().lower(),
                status,
                payment_status,
                idempotency_key,
                now,
                now,
            ),
        )
        self.conn.commit()

    def _ensure_stripe_payment_intent_column(self) -> None:
        """The payment intent of a paid checkout: what a refund or a dispute names.

        Run once at start, right after the table is created, so an older database gains the
        column before any webhook runs. Called from inside a writer it committed half of that
        writer (review of 2026-11-11).
        """
        try:
            cols = [r["name"] for r in self.conn.execute(
                "PRAGMA table_info(stripe_checkout_sessions)").fetchall()]
            if cols and "payment_intent" not in cols:
                self.conn.execute("ALTER TABLE stripe_checkout_sessions ADD COLUMN payment_intent TEXT")
            if cols:
                self.conn.execute("CREATE INDEX IF NOT EXISTS idx_stripe_sessions_payment_intent "
                                  "ON stripe_checkout_sessions(payment_intent)")
            self.conn.commit()
        except Exception as _suppressed_exc:
            log_suppressed(logger, "non-fatal (web/backend/services/commerce.py)", exc_info=_suppressed_exc)

    @_atomic
    def apply_stripe_reversal(self, event_id: str, event_type: str, *, payment_intent: str,
                              session_id: str = "") -> dict:
        """A refund or a dispute takes back the plan the checkout bought.

        The webhook acted only on completed checkouts, so a customer refunded or charging back
        kept maker/studio/enterprise with no expiry; the desks and HISTOR end access on the same
        events (audit 2026-11-11, desks-stripe-7). The customer drops to the best plan another
        still-paid checkout of theirs bought, else 'free' — but only when the reversed checkout
        is what put them on their current plan: a plan the operator set by hand is not this
        payment's to take back.
        """
        now = time.time()
        if self.conn.execute("SELECT 1 FROM stripe_webhook_events WHERE event_id = ?",
                             (event_id,)).fetchone() is not None:
            return {"already_processed": True, "plan_reverted": False}
        session = None
        if session_id:
            session = self.conn.execute("SELECT * FROM stripe_checkout_sessions WHERE session_id = ?",
                                        (session_id,)).fetchone()
        if session is None and payment_intent:
            session = self.conn.execute("SELECT * FROM stripe_checkout_sessions WHERE payment_intent = ?",
                                        (payment_intent,)).fetchone()
        if session is None:
            raise LookupError("no recorded checkout for that payment")
        kind = "disputed" if event_type == "charge.dispute.created" else "refunded"
        self.conn.execute(
            "INSERT INTO stripe_webhook_events (event_id, event_type, session_id, processed_at) VALUES (?, ?, ?, ?)",
            (event_id, event_type, session["session_id"], now))
        was_paid = session["payment_status"] == "paid"
        self.conn.execute(
            "UPDATE stripe_checkout_sessions SET payment_status = ?, payment_intent = COALESCE(payment_intent, ?), "
            "updated_at = ? WHERE session_id = ?",
            (kind, payment_intent or None, now, session["session_id"]))
        reverted = False
        if was_paid:
            plans = {"free": 0, "maker": 1, "studio": 2, "enterprise": 3}
            customer = self.get_customer(session["customer_id"])
            if customer and customer["plan"] == session["target_plan"]:
                standing = [r["target_plan"] for r in self.conn.execute(
                    "SELECT target_plan FROM stripe_checkout_sessions WHERE customer_id = ? AND payment_status = 'paid'",
                    (session["customer_id"],)).fetchall()]
                fallback = max(standing, key=lambda p: plans.get(p, 0), default="free")
                if fallback != customer["plan"]:
                    reverted = self.set_customer_plan(session["customer_id"], fallback)
                    logger.error("stripe: %s on %s — plan %s taken back to %s", kind, session["session_id"],
                                 customer["plan"], fallback)
        self.conn.commit()
        return {"already_processed": False, "plan_reverted": reverted, "reversal": kind}

    @_atomic
    def apply_stripe_webhook_event(
        self,
        event_id: str,
        event_type: str,
        session_id: str,
        payment_status: str,
        session_status: str,
        *,
        amount_total: int | None,
        currency: str,
        payment_intent: str = "",
    ) -> dict:
        if event_type not in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
            return {"already_processed": False, "plan_upgraded": False}
        now = time.time()
        existing = self.conn.execute(
            "SELECT event_id FROM stripe_webhook_events WHERE event_id = ?",
            (event_id,),
        ).fetchone()
        if existing is not None:
            return {"already_processed": True, "plan_upgraded": False}

        session = self.conn.execute(
            "SELECT * FROM stripe_checkout_sessions WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        if session is None:
            raise LookupError("Checkout session has not been recorded")
        if (type(amount_total) is not int or amount_total <= 0
                or amount_total != session["amount_total"] or currency != session["currency"]):
            raise ValueError("Stripe payment does not match the recorded checkout")
        if payment_status != "paid" or session_status != "complete":
            return {"already_processed": False, "plan_upgraded": False}
        if session["payment_status"] == "paid":
            return {"already_processed": True, "plan_upgraded": False}
        if session["payment_status"] in ("refunded", "disputed"):
            # Stripe does not order its events: the refund or dispute of this checkout was
            # handled first. The money went back, so the late "completed" grants nothing
            # (review of 2026-11-11).
            self.conn.execute(
                "INSERT INTO stripe_webhook_events (event_id, event_type, session_id, processed_at) VALUES (?, ?, ?, ?)",
                (event_id, event_type, session_id, now))
            self.conn.commit()
            return {"already_processed": False, "plan_upgraded": False, "reversed": session["payment_status"]}

        self.conn.execute(
            """
            INSERT INTO stripe_webhook_events (event_id, event_type, session_id, processed_at)
            VALUES (?, ?, ?, ?)
            """,
            (event_id, event_type, session_id, now),
        )
        self.conn.execute(
            """
            UPDATE stripe_checkout_sessions
            SET status = ?, payment_status = ?, updated_at = ?
            WHERE session_id = ?
            """,
            (session_status, payment_status, now, session_id),
        )
        if payment_intent:
            self.conn.execute("UPDATE stripe_checkout_sessions SET payment_intent = ? WHERE session_id = ?",
                              (payment_intent, session_id))

        plans = {"free": 0, "maker": 1, "studio": 2, "enterprise": 3}
        customer_id = session["customer_id"]
        target_plan = session["target_plan"]
        customer = self.get_customer(customer_id)
        plan_upgraded = False
        if customer and target_plan in plans and plans[target_plan] > plans.get(customer["plan"], 0):
            plan_upgraded = self.set_customer_plan(customer_id, target_plan)

        self.conn.commit()
        return {"already_processed": False, "plan_upgraded": plan_upgraded}

    def get_monthly_run_usage(self, customer_id: str, ts: Optional[float] = None) -> dict:
        now = ts or time.time()
        period_ym = time.strftime("%Y-%m", time.gmtime(now))
        row = self.conn.execute(
            "SELECT runs_count FROM customer_usage WHERE customer_id = ? AND period_ym = ?",
            (customer_id, period_ym),
        ).fetchone()
        runs = int(row["runs_count"]) if row else 0
        return {"period_ym": period_ym, "runs_count": runs}

    @_atomic
    def consume_monthly_run(self, customer_id: str, limit: int, ts: Optional[float] = None) -> dict:
        now = ts or time.time()
        period_ym = time.strftime("%Y-%m", time.gmtime(now))
        current = self.get_monthly_run_usage(customer_id, now)
        used = int(current.get("runs_count", 0))
        allowed = used < max(0, int(limit))
        if allowed:
            self.conn.execute(
                """
                INSERT INTO customer_usage (customer_id, period_ym, runs_count, updated_at)
                VALUES (?, ?, 1, ?)
                ON CONFLICT(customer_id, period_ym)
                DO UPDATE SET runs_count = runs_count + 1, updated_at = excluded.updated_at
                """,
                (customer_id, period_ym, now),
            )
            self.conn.commit()
            used += 1
        return {
            "allowed": allowed,
            "limit": int(limit),
            "used_after": used,
            "remaining": max(0, int(limit) - used),
            "period_ym": period_ym,
        }

    def decode_token(self, token: str) -> Optional[dict]:
        payload = decode_hs256_optional(
            token, self.jwt_secret, algorithms=[self.jwt_algorithm]
        )
        if payload and payload.get("jti") and self.token_revoked(str(payload["jti"])):
            return None
        return payload

    def revoke_token(self, token: str) -> bool:
        """End a customer session server-side (logout). Expired entries are pruned here."""
        payload = decode_hs256_optional(token, self.jwt_secret, algorithms=[self.jwt_algorithm])
        if not payload or not payload.get("jti"):
            return False
        now = time.time()
        self.conn.execute("DELETE FROM revoked_customer_tokens WHERE exp < ?", (now,))
        self.conn.execute(
            "INSERT OR IGNORE INTO revoked_customer_tokens (jti, exp) VALUES (?, ?)",
            (str(payload["jti"]), float(payload.get("exp") or now + self.jwt_expiry_seconds)),
        )
        self.conn.commit()
        return True

    def token_revoked(self, jti: str) -> bool:
        row = self.conn.execute("SELECT 1 FROM revoked_customer_tokens WHERE jti = ?", (jti,)).fetchone()
        return row is not None

    def get_order_by_tx_hash(self, tx_hash: str) -> Optional[dict]:
        tx = canonical_tx_hash(tx_hash)
        if not tx:
            return None
        row = self.conn.execute(
            f"SELECT * FROM orders WHERE ({_TX_ID_SQL}) = ? AND tx_hash IS NOT NULL AND tx_hash != ''",
            (tx,),
        ).fetchone()
        return dict(row) if row else None

    def completed_checkout(self, payment_id: str, customer_id: str) -> Optional[dict]:
        """Recover the customer's committed receipt after pending-quote cleanup."""
        with self._db_lock:
            row = self.conn.execute(
                """SELECT o.id AS order_id, o.payment_id, o.product_id, o.amount, o.currency,
                          o.tx_hash, o.created_at AS confirmed_at, l.license_key
                   FROM orders o JOIN licenses l ON l.order_id = o.id AND l.license_key = o.license_key
                   WHERE o.payment_id = ? AND o.customer_id = ? AND l.customer_id = o.customer_id
                     AND l.product_id = o.product_id AND o.status = 'paid' AND l.status = 'active'""",
                (payment_id, customer_id),
            ).fetchone()
        return dict(row) if row else None

    def create_order_and_license(
        self,
        customer_id: str,
        customer_email: str,
        payment_id: str,
        product_id: str,
        amount: float,
        currency: str,
        tx_hash: str,
        referral_source: str | None = None,
    ) -> dict:
        # One lock for the whole check-insert-commit. The connection is shared by every
        # request thread and holds ONE transaction, so with only per-statement locking
        # another request's rollback (or commit) could land between the two INSERTs:
        # the order vanished while its license was still committed, or a half-written
        # order was committed by someone else's commit.
        with self._db_lock:
            existing = self.conn.execute(
                "SELECT * FROM orders WHERE payment_id = ?",
                (payment_id,),
            ).fetchone()
            if existing is not None:
                return dict(existing)

            tx_clean = canonical_tx_hash(tx_hash)
            tx_hash = tx_clean
            if tx_clean:
                dup = self.get_order_by_tx_hash(tx_clean)
                if dup is not None and dup.get("payment_id") != payment_id:
                    raise TxHashAlreadyUsedError(tx_clean, str(dup.get("payment_id")))

            order_id = f"ord-{uuid.uuid4().hex[:12]}"
            license_key = f"lic-{uuid.uuid4().hex}-{uuid.uuid4().hex[:8]}"
            now = time.time()
            order = {
                "id": order_id,
                "customer_id": customer_id,
                "customer_email": customer_email,
                "payment_id": payment_id,
                "product_id": product_id,
                "amount": amount,
                "currency": currency,
                "tx_hash": tx_hash,
                "referral_source": referral_source,
                "status": "paid",
                "license_key": license_key,
                "created_at": now,
            }
            # The UNIQUE(tx_hash) violation is raised by execute(), not by commit() —
            # wrapping only the commit meant a duplicate tx_hash escaped as a raw
            # IntegrityError (500) instead of TxHashAlreadyUsedError, leaving the caller's
            # payment stuck in a non-pending status.
            try:
                self.conn.execute(
                    """
                    INSERT INTO orders
                    (id, customer_id, customer_email, payment_id, product_id, amount, currency, tx_hash, referral_source, status, license_key, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order_id,
                        customer_id,
                        customer_email,
                        payment_id,
                        product_id,
                        amount,
                        currency,
                        tx_hash,
                        referral_source,
                        "paid",
                        license_key,
                        now,
                    ),
                )
                self.conn.execute(
                    """
                    INSERT INTO licenses
                    (license_key, order_id, customer_id, product_id, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (license_key, order_id, customer_id, product_id, "active", now),
                )
                self.conn.commit()
            except sqlite3.IntegrityError as exc:
                self.conn.rollback()
                if tx_clean:
                    dup = self.get_order_by_tx_hash(tx_clean)
                    if dup is not None:
                        raise TxHashAlreadyUsedError(tx_clean, str(dup.get("payment_id"))) from exc
                raise
            except BaseException:
                # An I/O error or cancellation between INSERTs must not leave a
                # partial order for this connection's next request to commit.
                self.conn.rollback()
                raise
            return order

    def get_orders_for_customer(self, customer_id: str) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM orders WHERE customer_id = ? ORDER BY created_at DESC",
            (customer_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def build_download_archive(self, order: dict) -> Path:
        product_id = order["product_id"]
        order_id = order["id"]
        if any(not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", value)
               for value in (product_id, order_id)):
            raise ValueError("Invalid product or order ID")
        code_root = (self._data_root_for_artifacts() / "code").resolve()
        source_dir = code_root / product_id
        if source_dir.is_symlink() or not source_dir.is_dir() or not source_dir.resolve().is_relative_to(code_root):
            raise FileNotFoundError("Generated product files are missing")
        # New namespace: cached ZIPs made before source filtering must never be served.
        archive_name = f"{order_id}-{product_id}-source-v2.zip"
        archive_path = self.downloads_dir / archive_name
        if archive_path.is_symlink():
            raise ValueError("Invalid archive path")
        if archive_path.exists():
            return archive_path
        from web.backend.services.customer_package import write_product_source

        with tempfile.NamedTemporaryFile(dir=self.downloads_dir, suffix=".zip.tmp", delete=False) as handle:
            temporary = Path(handle.name)
        try:
            with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as zf:
                write_product_source(zf, source_dir)
                readme = (
                    f"Order: {order_id}\n"
                    f"Product: {product_id}\n"
                    f"License: {order['license_key']}\n"
                )
                zf.writestr("LICENSE.txt", readme)
            temporary.replace(archive_path)
        finally:
            temporary.unlink(missing_ok=True)
        return archive_path

    # --- Demo notes (E2E / teaching CRUD; scoped per customer) -----------------

    @_atomic
    def create_demo_note(self, customer_id: str, title: str, body: str) -> dict:
        note_id = f"note-{uuid.uuid4().hex[:12]}"
        now = time.time()
        t = (title or "").strip()[:500]
        b = (body or "").strip()[:8000]
        if len(t) < 1:
            raise ValueError("title_required")
        self.conn.execute(
            """
            INSERT INTO customer_demo_notes (id, customer_id, title, body, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (note_id, customer_id, t, b, now, now),
        )
        self.conn.commit()
        return {"id": note_id, "customer_id": customer_id, "title": t, "body": b, "created_at": now, "updated_at": now}

    def list_demo_notes(self, customer_id: str) -> list[dict]:
        rows = self.conn.execute(
            """
            SELECT id, customer_id, title, body, created_at, updated_at
            FROM customer_demo_notes
            WHERE customer_id = ?
            ORDER BY updated_at DESC
            """,
            (customer_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    @_atomic
    def update_demo_note(self, customer_id: str, note_id: str, title: str | None, body: str | None) -> Optional[dict]:
        row = self.conn.execute(
            "SELECT id FROM customer_demo_notes WHERE id = ? AND customer_id = ?",
            (note_id, customer_id),
        ).fetchone()
        if row is None:
            return None
        cur = self.conn.execute(
            "SELECT title, body FROM customer_demo_notes WHERE id = ?",
            (note_id,),
        ).fetchone()
        new_title = (title.strip()[:500] if title is not None else cur["title"])
        new_body = (body.strip()[:8000] if body is not None else cur["body"])
        if isinstance(title, str) and len(new_title) < 1:
            raise ValueError("title_required")
        now = time.time()
        self.conn.execute(
            """
            UPDATE customer_demo_notes
            SET title = ?, body = ?, updated_at = ?
            WHERE id = ? AND customer_id = ?
            """,
            (new_title, new_body, now, note_id, customer_id),
        )
        self.conn.commit()
        return {
            "id": note_id,
            "customer_id": customer_id,
            "title": new_title,
            "body": new_body,
            "updated_at": now,
        }

    @_atomic
    def delete_demo_note(self, customer_id: str, note_id: str) -> bool:
        cur = self.conn.execute(
            "DELETE FROM customer_demo_notes WHERE id = ? AND customer_id = ?",
            (note_id, customer_id),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None
            self._locked_conn = None
