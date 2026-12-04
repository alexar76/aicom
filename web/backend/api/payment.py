"""
Payment API
===========
Endpoints for real crypto payment processing with on-chain transaction verification.
Checkout accepts USDT/USDC on configured EVM networks and USDC on Solana.

Recipient addresses are loaded from runtime config.
"""

from __future__ import annotations

import asyncio
import fcntl
import hashlib
from contextlib import asynccontextmanager, contextmanager
import hmac
import json
import logging
import math
import os
import time
import uuid
from typing import Optional

from core.paths import config_path, pending_payments_path
from core.json_state import write_json_atomic
from core.config_merge import load_merged_config

from fastapi import APIRouter, Depends, Header, HTTPException, Query

from web.backend.core.admin_roles import AdminRole, normalize_role, require_admin_with_rbac
from web.backend.services.customer_auth import require_customer
from web3 import Web3
from web.backend.schemas.api_requests import ConfirmPaymentRequest, CreatePaymentRequest
from web3.exceptions import ContractLogicError, TransactionNotFound
from eth_abi import encode as abi_encode

# Unified multi-chain network registry + health-checked RPC failover (EVM + Solana).
from aimarket_hub import chain_net
from web.backend.services.commerce import CommerceService, TxHashAlreadyUsedError
from web.backend.services.ai_market_protocol.channels import claim_transfer
from web.backend.services.payment_claim import (
    DOOR_CHECKOUT, canonical_tx_hash, checkout_tx_hash, claim_message, verify_claim)
from core.public_site_url import resolve_public_site_url
from web.backend.services.storefront_pricing import checkout_usdt_from_sales_file
from web.backend.services.checkout_quote import seal_quote

logger = logging.getLogger(__name__)

# Fallback when product has no usable price in sales_config (align with storefront default landing SKU).
DEFAULT_CHECKOUT_AMOUNT_USDT = 4.99


def _catalog_checkout_usdt(product_id: str) -> float:
    """Authoritative checkout price — never trust a client-supplied amount."""
    price = checkout_usdt_from_sales_file(
        product_id, default_usdt=DEFAULT_CHECKOUT_AMOUNT_USDT
    )
    if price <= 0:
        raise HTTPException(status_code=400, detail="Product not purchasable")
    return float(price)

router = APIRouter(prefix="/api/payment", tags=["payment"])

# ── Wallet addresses (merged platform config; see docs/configuration.md) ──
_CONFIG_CACHE: dict | None = None
_CONFIG_PATH = config_path()

# No usable default: an unset recipient must FAIL at payment-creation time rather
# than silently settle to the zero address (EVM) or the system program (Solana),
# which would burn / misdirect customer funds. The empty string is the explicit
# "unconfigured" sentinel; _ensure_recipient_configured() rejects it at request time.
# (security/prod_startup_guard.py enforces the startup-time counterpart.)
RECIPIENT_ADDRESS_EVM = ""
RECIPIENT_ADDRESS_SOLANA = ""

# Addresses that are syntactically valid but are NOT real wallets — accepting any
# of these as a settlement recipient means funds are unrecoverable. The EVM zero
# address and the Solana system-program address are the canonical placeholders the
# old defaults used; reject them (and any all-zero EVM address) defensively.
_PLACEHOLDER_EVM_ADDRESSES = frozenset(
    {
        "0x0000000000000000000000000000000000000000",
        "0x000000000000000000000000000000000000dead",
    }
)
_PLACEHOLDER_SOLANA_ADDRESSES = frozenset(
    {
        "11111111111111111111111111111111",  # system program
    }
)


def _is_placeholder_recipient(chain: str, address: str) -> bool:
    """True when ``address`` is unset or a known burn/placeholder for ``chain``."""
    addr = (address or "").strip()
    if not addr:
        return True
    if chain == "solana":
        return addr in _PLACEHOLDER_SOLANA_ADDRESSES
    low = addr.lower()
    if low in _PLACEHOLDER_EVM_ADDRESSES:
        return True
    # Any all-zero EVM address (regardless of length quirks) is a burn address.
    return low.startswith("0x") and set(low[2:]) <= {"0"}


def _ensure_recipient_configured(chain: str, address: str) -> str:
    """Fail loudly if no real recipient is configured for ``chain``.

    Raises HTTP 503 (operator misconfiguration, not a client error) so a payment
    is never created pointing at a zero/placeholder address that would burn funds.
    """
    if _is_placeholder_recipient(chain, address):
        logger.error(
            "Refusing to create payment: recipient address for chain '%s' is unset or a "
            "placeholder (%r). Set crypto.wallet_addresses.%s in config or AIMARKET_PAYMENT_RECIPIENT.",
            chain,
            address,
            "solana" if chain == "solana" else "evm",
        )
        raise HTTPException(
            status_code=503,
            detail=(
                "Payment processing is not configured: no settlement wallet is set for "
                f"chain '{chain}'. Contact the operator."
            ),
        )
    return address


def _load_crypto_config() -> dict:
    """Load crypto payment settings from merged YAML (with fallback to defaults)."""
    global _CONFIG_CACHE
    try:
        cfg = load_merged_config(_CONFIG_PATH)
        crypto = cfg.get("crypto", {})
        if isinstance(crypto, dict):
            _CONFIG_CACHE = crypto
            return crypto
        return _CONFIG_CACHE or {}
    except Exception:
        return _CONFIG_CACHE or {}


def _reload_addresses_from_config():
    """Reload wallet addresses from config (authoritative) with a shared env fallback.

    The factory's recipient is the merged config ``crypto.wallet_addresses.evm``.
    Config wins when set — we never let a possibly-stale env var silently redirect
    funds. When config is empty (its default), fall back to ``AIMARKET_PAYMENT_RECIPIENT``,
    the same env var the alien-monitor reads, so the factory and the monitor resolve
    the same recipient in env-only deployments. Divergence is logged loudly.
    """
    global RECIPIENT_ADDRESS_EVM, RECIPIENT_ADDRESS_SOLANA
    crypto = _load_crypto_config()
    wallets = crypto.get("wallet_addresses", {})
    cfg_evm = str(wallets.get("evm") or "").strip()
    env_evm = (os.environ.get("AIMARKET_PAYMENT_RECIPIENT") or "").strip()
    if cfg_evm:
        RECIPIENT_ADDRESS_EVM = cfg_evm
        if env_evm and env_evm.lower() != cfg_evm.lower():
            logger.warning(
                "Payment recipient mismatch: config crypto.wallet_addresses.evm=%s wins over "
                "AIMARKET_PAYMENT_RECIPIENT=%s (alien-monitor reads the env). Set both to the "
                "same address to keep the monitor and the factory in sync.",
                cfg_evm,
                env_evm,
            )
    elif env_evm:
        RECIPIENT_ADDRESS_EVM = env_evm
        logger.info("Payment recipient (EVM) taken from AIMARKET_PAYMENT_RECIPIENT env (config empty)")
    if wallets.get("solana"):
        RECIPIENT_ADDRESS_SOLANA = wallets["solana"]
    logger.info(
        f"Wallet addresses loaded: evm={RECIPIENT_ADDRESS_EVM}, "
        f"solana={RECIPIENT_ADDRESS_SOLANA[:8]}..."
    )


# Load addresses on module import
_reload_addresses_from_config()

# ── Payment tracking (memory + disk so metrics / restarts see pending state) ─
PENDING_PAYMENTS_FILE = pending_payments_path()
_pending_payments: dict[str, dict] = {}
_confirm_locks: dict[str, asyncio.Lock] = {}
commerce = CommerceService()


_pending_version: tuple | None = None


def _version(stat):
    return (PENDING_PAYMENTS_FILE, stat.st_ino, stat.st_size, stat.st_mtime_ns)


def _read_pending():
    try:
        with PENDING_PAYMENTS_FILE.open(encoding="utf-8") as handle:
            rows = json.load(handle)
            version = _version(os.fstat(handle.fileno()))
    except FileNotFoundError:
        return {}, None
    if not isinstance(rows, dict) or any(not isinstance(row, dict) for row in rows.values()):
        raise ValueError("Invalid pending payment history")
    return rows, version


@contextmanager
def _pending_lock(suffix: str, *, wait: bool = True):
    path = PENDING_PAYMENTS_FILE.with_name(PENDING_PAYMENTS_FILE.name + suffix)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = path.open("a+b")
    except OSError as exc:
        raise HTTPException(status_code=503, detail="Payment storage is unavailable") from exc
    with handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise HTTPException(status_code=409, detail="A payment is being updated; retry shortly") from exc
        except OSError as exc:
            raise HTTPException(status_code=503, detail="Payment storage is unavailable") from exc
        yield


def _refresh_pending_payments():
    global _pending_version
    try:
        if _version(PENDING_PAYMENTS_FILE.stat()) == _pending_version:
            return
        rows, version = _read_pending()
        if version is None:
            raise HTTPException(status_code=503, detail="Pending payment history is unavailable")
        for row in rows.values():
            if row.get("status") == "confirming":
                row["status"] = "pending_confirmation" if row.get("tx_hash") else "pending"
        _pending_payments.clear()
        _pending_payments.update(rows)
        _pending_version = version
    except FileNotFoundError:
        if _pending_version and _pending_version[0] == PENDING_PAYMENTS_FILE:
            raise HTTPException(status_code=503, detail="Pending payment history is unavailable")
    except (OSError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=503, detail="Pending payment history is unavailable") from exc


@asynccontextmanager
async def _checkout_update(payment_id: str):
    # A bounded number of lock files protects the same quote across API workers.
    # Return promptly on contention rather than blocking a worker's event loop
    # while another worker waits for the chain. Other quotes can still progress.
    stripe = hashlib.sha256(payment_id.encode()).hexdigest()[:2]
    with _pending_lock(".checkout-" + stripe + ".lock", wait=False):
        _refresh_pending_payments()
        yield


def _persist_pending_payment(payment_id: str) -> None:
    global _pending_version
    try:
        with _pending_lock(".lock"):
            previous, version = _read_pending()
            if version is None and _pending_version and _pending_version[0] == PENDING_PAYMENTS_FILE:
                raise ValueError("Missing pending payment history")
            rows = previous
            if payment_id in _pending_payments:
                rows[payment_id] = _pending_payments[payment_id]
            else:
                rows.pop(payment_id, None)
            write_json_atomic(PENDING_PAYMENTS_FILE, rows)
            # If another process added a quote, read its committed row on the
            # next request. Keep references used by this in-flight operation.
            _pending_version = _version(PENDING_PAYMENTS_FILE.stat()) if rows == _pending_payments else None
    except (OSError, ValueError, TypeError) as exc:
        logger.exception("Could not persist pending payments")
        raise HTTPException(status_code=503, detail=(
            "Payment storage is temporarily unavailable; keep this payment and transaction ID and retry."
        )) from exc


def _quote_seal(payment: dict, *, create_key: bool = True) -> str:
    """Authenticate the issued price, independently of later catalog changes."""
    try:
        return seal_quote(payment, PENDING_PAYMENTS_FILE, create_key=create_key)
    except (OSError, RuntimeError) as exc:
        logger.exception("Checkout quote key is unavailable")
        raise HTTPException(status_code=503, detail=(
            "Payment quote verification is temporarily unavailable; contact support with this payment ID."
        )) from exc


def _complete_checkout(payment: dict, order: dict, tx_hash: str) -> None:
    """Publish success only for a committed order; retain retries on cleanup failure."""
    payment.update(status="confirmed", tx_hash=tx_hash,
                   order_id=order["id"], license_key=order["license_key"])
    payment_id = payment["payment_id"]
    _pending_payments.pop(payment_id, None)
    try:
        _persist_pending_payment(payment_id)
    except BaseException:
        _pending_payments[payment_id] = payment
        raise


def _payment_block_time(chain: str, verified: dict) -> float | None:
    """Read inclusion time only when an expired quote needs reconciliation."""
    try:
        if verified.get("block_time") is not None:
            value = float(verified["block_time"])
        else:
            pool = _pool_for_chain(chain)
            if pool is None:
                return None
            height = int(verified["block_number"])
            if chain == "solana":
                value = float(pool.call("getBlockTime", [height]))
            else:
                block = pool.call("eth_getBlockByNumber", [hex(height), False])
                value = float(int(block["timestamp"], 16))
        return value if math.isfinite(value) and value > 0 else None
    except Exception:
        return None  # Keep the quote and transfer for operator review, never guess.


def _load_pending_payments_from_disk() -> None:
    """Load historical quotes without rewriting other workers' state during startup."""
    global _pending_version
    _pending_version = None
    try:
        _refresh_pending_payments()
    except HTTPException:
        logger.warning("Pending payment history unavailable at startup; mutations will retry")


_load_pending_payments_from_disk()

def _env_truthy(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes", "on")


def payment_testnet_enabled() -> bool:
    return _env_truthy("AIFACTORY_PAYMENT_TESTNET")


def payment_verify_stub_enabled() -> bool:
    """Testnet-only stub for confirmation UX (browser/CI); never on mainnet.

    Fail-closed in production: even if an operator accidentally leaves
    ``AIFACTORY_PAYMENT_VERIFY_STUB=1`` (and somehow ``AIFACTORY_PAYMENT_TESTNET``)
    set, the stub is hard-disabled whenever the deployment self-identifies as
    production (``AIFACTORY_ENV``/``AIFACTORY_PROD``/``AIFACTORY_PRODUCTION``).
    Acceptance requires the explicit, non-default opt-in below (S2).
    """
    from web.backend.services.ai_market_protocol.config import _is_production_env

    if _is_production_env():
        return False
    return payment_testnet_enabled() and _env_truthy("AIFACTORY_PAYMENT_VERIFY_STUB")


# ── Multi-chain RPC: health-checked failover pools (EVM + Solana) ───────────
# URLs, chain-ids and failover live in the shared chain_net registry (default Base + our
# demo contracts; testnet variants when AIFACTORY/AIMARKET testnet is enabled). Each chain
# gets one RpcPool that prefers the highest-priority *healthy* endpoint, fails over on error,
# and returns to the preferred default once it recovers. Legacy AIFACTORY_PAYMENT_RPC_* /
# *_RPC_URL env vars are still honoured (folded in by chain_net), so existing config keeps
# working and simply gains failover.
_PAYMENT_CHAINS = ("base", "arbitrum", "ethereum", "solana")

# Per-call RPC timeout (s) — short enough to fail over briskly, not hang a checkout.
_RPC_TIMEOUT = float(os.environ.get("AIFACTORY_PAYMENT_RPC_TIMEOUT", "15") or "15")

# Kept as the supported-chain membership map + a representative URL, sourced from chain_net
# so there is a single source of truth for endpoints.
RPC_ENDPOINTS = {
    nid: chain_net.network(nid, testnet=payment_testnet_enabled()).rpc_urls[0]
    for nid in _PAYMENT_CHAINS
}

_RPC_POOLS: dict[str, chain_net.RpcPool] = {}


def _pool_for_chain(chain: str) -> Optional[chain_net.RpcPool]:
    """Cached health-checked RPC pool for a payment chain (None if unsupported/unconfigured)."""
    testnet = payment_testnet_enabled()
    key = f"{chain}:{int(testnet)}"
    pool = _RPC_POOLS.get(key)
    if pool is None:
        try:
            spec = chain_net.network(chain, testnet=testnet)
            pool = chain_net.RpcPool(spec, timeout=_RPC_TIMEOUT)
        except chain_net.ChainNetError:
            return None
        _RPC_POOLS[key] = pool
    return pool

# ── ERC20 token contract addresses per chain ────────────────────────────────
TOKEN_ADDRESSES = {
    "base": {
        "USDT": "0xfde4C96c8593536E31F229EA8f37b2ADa2699bb2",
        "USDC": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
    },
    "arbitrum": {
        "USDT": "0xFd086bC7CD5C481DCC9C85ebE478A1C0b69FCbb9",
        "USDC": "0xaf88d065e77c8cC2239327C5EDb3A432268e5831",
    },
}
if payment_testnet_enabled():
    TOKEN_ADDRESSES = {
        "base": {
            "USDC": "0x036CbD53842c6846639782599ee2Ba9d052Ce55f",
        },
        "arbitrum": {
            "USDC": "0x75faf114eafb1BDbe2F0316DF893FD858CE0AA96",
        },
    }

# New quotes and checkout discovery use the verifier's ERC-20 allowlist.
# Existing quotes still go through the confirmation and claim-review paths.
SUPPORTED_CHAINS = [
    {
        "id": chain,
        "name": testnet_name if payment_testnet_enabled() else name,
        "icon": icon,
        "tokens": list(tokens),
    }
    for chain, name, testnet_name, icon, tokens in (
        ("base", "Base", "Base Sepolia", "🔵", TOKEN_ADDRESSES["base"]),
        ("arbitrum", "Arbitrum", "Arbitrum Sepolia", "🔴", TOKEN_ADDRESSES["arbitrum"]),
        ("solana", "Solana", "Solana Devnet", "🟣", ("USDC",)),
    )
]
CHECKOUT_TOKENS = {chain["id"]: tuple(chain["tokens"]) for chain in SUPPORTED_CHAINS}

MIN_CONFIRMATIONS = max(
    1,
    int(os.environ.get("AIFACTORY_PAYMENT_MIN_CONFIRMATIONS", "2") or "2"),
)

# Mainnet USDC mint (SPL) — used when checkout currency is USDC on Solana.
SOLANA_USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"

# Allow tiny float/rounding slack (0.1%) on token amounts.
_AMOUNT_TOLERANCE_RATIO = 0.001

# ── Token decimals (6 for USDC everywhere; USDT: 18 on Base, 6 on Arbitrum) ─
TOKEN_DECIMALS = {
    ("base", "USDT"): 18,
    ("base", "USDC"): 6,
    ("arbitrum", "USDT"): 6,
    ("arbitrum", "USDC"): 6,
    ("ethereum", "USDT"): 6,
    ("ethereum", "USDC"): 6,
}

# ERC20 Transfer event signature: keccak256("Transfer(address,address,uint256)")
TRANSFER_EVENT_SIG = Web3.keccak(text="Transfer(address,address,uint256)").hex()


# ═════════════════════════════════════════════════════════════════════════════
# On-chain verification helpers
# ═════════════════════════════════════════════════════════════════════════════

def _get_address_for_chain(chain: str) -> str:
    """Return the fixed recipient address for the given chain."""
    if chain == "solana":
        return RECIPIENT_ADDRESS_SOLANA
    return RECIPIENT_ADDRESS_EVM


def _minimum_paid_amount(expected_amount: float) -> float:
    if expected_amount <= 0:
        return 0.0
    return expected_amount * (1.0 - _AMOUNT_TOLERANCE_RATIO)


def _confirmations_sufficient(confirmations: int) -> bool:
    return int(confirmations) >= MIN_CONFIRMATIONS


def _stub_verify_result(confirmations: int) -> dict:
    """Synthetic on-chain result for testnet checkout drills (AIFACTORY_PAYMENT_VERIFY_STUB)."""
    conf = max(0, int(confirmations))
    if _confirmations_sufficient(conf):
        return {
            "verified": True,
            "confirmations": conf,
            "from": "0x" + "a" * 40,
            "block_number": 1000 + conf,
        }
    if conf > 0:
        return {
            "verified": False,
            "pending": True,
            "confirmations": conf,
            "error": f"Awaiting confirmations ({conf}/{MIN_CONFIRMATIONS})",
        }
    return {"verified": False, "error": "Transaction not found on chain"}


def _verify_evm_transaction(
    chain: str,
    tx_hash: str,
    expected_recipient: str,
    expected_amount: float,
    expected_token: str,
) -> dict:
    """
    Verify an EVM transaction on-chain by querying the public RPC.

    Checks performed:
    1. Transaction exists and has a receipt
    2. Receipt status == 1 (success)
    3. For native ETH: ``tx.to`` matches recipient and ``tx.value >= amount``
    4. For ERC20 tokens: logs contain a Transfer event where ``to`` matches
       the recipient and the transferred value >= expected amount
    5. Confirmations must be >= MIN_CONFIRMATIONS before settlement
    """
    pool = _pool_for_chain(chain)
    if pool is None:
        return {"verified": False, "error": f"Unsupported chain: {chain}"}

    # ── Fetch transaction & receipt (with RPC failover) ──────────────────
    # `_fetch` raises only on transport failure (→ chain_net fails over to the next
    # endpoint); a definitive "not found" is returned as a sentinel so it is NOT retried.
    _NOT_FOUND = {"__not_found__": True}

    def _fetch(url: str):
        w3 = Web3(Web3.HTTPProvider(
            url,
            request_kwargs={"timeout": _RPC_TIMEOUT, "headers": {"User-Agent": chain_net.user_agent()}},
        ))
        try:
            tx = w3.eth.get_transaction(tx_hash)
            receipt = w3.eth.get_transaction_receipt(tx_hash)
        except TransactionNotFound:
            return _NOT_FOUND
        return tx, receipt, w3.eth.block_number

    try:
        fetched = pool.run(_fetch)
    except chain_net.AllEndpointsDown as exc:
        # Endpoint exceptions can contain credentials; record their type, not their text.
        logger.warning("EVM RPC unavailable for %s (%s)", chain, type(exc).__name__)
        return {"verified": False, "unavailable": True,
                "error": "Could not reach the blockchain RPC (all endpoints unavailable)"}
    if fetched is _NOT_FOUND:
        return {"verified": False, "error": "Transaction not found on chain"}
    tx, receipt, current_block = fetched

    # ── Receipt status ───────────────────────────────────────────────────
    if receipt.get("status") != 1:
        return {"verified": False, "error": "Transaction failed (receipt status != 1)"}

    # ── Confirmations ────────────────────────────────────────────────────
    confirmations = current_block - receipt.get("blockNumber", current_block)
    if confirmations < 0:
        confirmations = 0

    recipient_checksum = Web3.to_checksum_address(expected_recipient)

    # ── Native ETH transfer ──────────────────────────────────────────────
    if expected_token == "ETH":
        tx_to = tx.get("to")
        if not tx_to:
            return {"verified": False, "error": "Contract creation transactions are not accepted"}

        try:
            tx_to_checksum = Web3.to_checksum_address(tx_to)
        except Exception:
            return {"verified": False, "error": f"Invalid 'to' address in transaction: {tx_to}"}

        if tx_to_checksum != recipient_checksum:
            return {
                "verified": False,
                "error": f"Transaction recipient mismatch. Expected {recipient_checksum}, got {tx_to}",
            }

        value_eth = float(Web3.from_wei(tx.get("value", 0), "ether"))
        min_amount = _minimum_paid_amount(expected_amount)
        if value_eth < min_amount:
            return {
                "verified": False,
                "error": f"Insufficient amount. Expected ≥{expected_amount} ETH, got {value_eth} ETH",
            }

        if not _confirmations_sufficient(confirmations):
            return {
                "verified": False,
                "pending": True,
                "confirmations": confirmations,
                "error": f"Awaiting confirmations ({confirmations}/{MIN_CONFIRMATIONS})",
            }

        return {
            "verified": True,
            "confirmations": confirmations,
            "from": tx.get("from"),
            "to": tx_to,
            "amount": value_eth,
            "block_number": receipt.get("blockNumber"),
        }

    # ── ERC20 token transfer (USDT / USDC) ───────────────────────────────
    token_addresses = TOKEN_ADDRESSES.get(chain, {})
    token_addr = token_addresses.get(expected_token)
    if not token_addr:
        return {"verified": False, "error": f"Token {expected_token} is not supported on {chain}"}

    token_addr_checksum = Web3.to_checksum_address(token_addr)
    decimals = TOKEN_DECIMALS.get((chain, expected_token), 6)

    for log in receipt.get("logs", []):
        log_addr = log.get("address")
        if not log_addr:
            continue

        try:
            log_addr_checksum = Web3.to_checksum_address(log_addr)
        except Exception:
            continue

        if log_addr_checksum != token_addr_checksum:
            continue

        topics = log.get("topics", [])
        if len(topics) < 3:
            continue

        if topics[0].hex() != TRANSFER_EVENT_SIG:
            continue

        try:
            # topics[1] = from, topics[2] = to (both padded to 32 bytes)
            from_addr = Web3.to_checksum_address("0x" + topics[1].hex()[-40:])
            to_addr = Web3.to_checksum_address("0x" + topics[2].hex()[-40:])

            if to_addr != recipient_checksum:
                continue

            # Decode value from log data
            data = log.get("data", b"")
            raw = bytes.fromhex(data.removeprefix("0x")) if isinstance(data, str) else bytes(data)
            if len(raw) != 32:
                continue
            value_raw = int.from_bytes(raw, "big")
            value_transferred = value_raw / (10 ** decimals)

            min_amount = _minimum_paid_amount(expected_amount)
            if value_transferred < min_amount:
                continue  # Transfer exists but amount is too low

            if not _confirmations_sufficient(confirmations):
                return {
                    "verified": False,
                    "pending": True,
                    "confirmations": confirmations,
                    "error": f"Awaiting confirmations ({confirmations}/{MIN_CONFIRMATIONS})",
                }

            return {
                "verified": True,
                "confirmations": confirmations,
                "from": from_addr,
                "to": to_addr,
                "amount": value_transferred,
                "token": expected_token,
                "block_number": receipt.get("blockNumber"),
            }
        except Exception:
            continue

    return {
        "verified": False,
        "error": (
            f"No valid {expected_token} transfer to {recipient_checksum} "
            f"found in transaction logs"
        ),
    }


# EIP-1271: isValidSignature(bytes32,bytes) returns this selector when the wallet signed.
_ERC1271_SELECTOR = bytes.fromhex("1626ba7e")
_ERC1271_MAGIC = _ERC1271_SELECTOR + b"\0" * 28


def _contract_wallet_accepts(chain: str, wallet: str, digest: bytes, signature: bytes) -> bool:
    """Ask a smart contract wallet whether it signed ``digest`` (EIP-1271).

    A contract has no key to recover, so the only proof it can give is its own
    answer. Two guards keep that answer meaningful: an address with no code is not
    asked (a key wallet is judged by ecrecover alone), and a contract that also
    accepts a blank signature accepts anyone's, so its yes proves nothing.
    """
    pool = _pool_for_chain(chain)
    if pool is None or chain == "solana":
        return False
    try:
        target = Web3.to_checksum_address(wallet)
    except Exception:
        return False

    def _accepts(w3: Web3, candidate: bytes) -> bool:
        data = _ERC1271_SELECTOR + abi_encode(["bytes32", "bytes"], [digest, candidate])
        try:
            out = w3.eth.call({"to": target, "data": "0x" + data.hex()})
        except ContractLogicError:
            return False  # a revert is the wallet saying no
        return bytes(out)[:32] == _ERC1271_MAGIC

    def _ask(url: str) -> bool:
        w3 = Web3(Web3.HTTPProvider(
            url,
            request_kwargs={"timeout": _RPC_TIMEOUT, "headers": {"User-Agent": chain_net.user_agent()}},
        ))
        if not w3.eth.get_code(target):
            return False
        return _accepts(w3, signature) and not _accepts(w3, b"\0" * 65)

    try:
        return bool(pool.run(_ask))
    except chain_net.AllEndpointsDown as exc:
        logger.warning("EVM RPC unavailable for contract-wallet check on %s (%s)", chain, type(exc).__name__)
        return False


# ── Solana verification ──────────────────────────────────────────────────────


def _solana_confirmations(status: dict) -> int:
    if status.get("err") is not None:
        return 0
    if status.get("confirmationStatus") == "finalized":
        return MIN_CONFIRMATIONS
    conf = status.get("confirmations")
    if conf is not None:
        try:
            return max(0, int(conf))
        except (TypeError, ValueError):
            pass
    return 0


def _solana_token_balance_delta(meta: dict, owner: str, mint: str) -> Optional[float]:
    """Net SPL token UI amount received by ``owner`` for ``mint`` in this transaction."""

    def _index(balances: list) -> dict[tuple[str, str], float]:
        out: dict[tuple[str, str], float] = {}
        for entry in balances or []:
            if not isinstance(entry, dict):
                continue
            if entry.get("owner") != owner or entry.get("mint") != mint:
                continue
            ui = entry.get("uiTokenAmount") or {}
            if "amount" in ui:
                # The RPC's raw u64 amount remains available when uiAmount is null.
                raw, decimals = ui["amount"], ui.get("decimals")
                if (not isinstance(raw, str) or not raw.isascii() or not raw.isdecimal()
                        or len(raw) > 20 or int(raw) > 2**64 - 1
                        or type(decimals) is not int or not 0 <= decimals <= 255):
                    raise ValueError("Malformed SPL token amount")
                amount = int(raw) / (10 ** decimals)
            else:
                amount = float(ui["uiAmount"])
            if not math.isfinite(amount) or amount < 0:
                raise ValueError("Invalid SPL token balance")
            # An owner can hold several token accounts for one mint; assigning here
            # kept only the last entry, so the delta measured one arbitrary account
            # instead of everything the recipient received.
            out[(owner, mint)] = out.get((owner, mint), 0.0) + amount
        return out

    pre = _index(meta.get("preTokenBalances") or [])
    post = _index(meta.get("postTokenBalances") or [])
    key = (owner, mint)
    return post.get(key, 0.0) - pre.get(key, 0.0)


def _verify_solana_transaction(
    tx_hash: str,
    expected_recipient: str,
    expected_amount: float,
    expected_token: str = "SOL",
) -> dict:
    """
    Verify a Solana transaction on-chain (native SOL or SPL USDC).

    Never marks verified when amount is below expectation or confirmations are insufficient.
    """
    pool = _pool_for_chain("solana")
    if pool is None:
        return {"verified": False, "error": "Solana RPC endpoint not configured"}

    token = (expected_token or "SOL").upper()
    min_amount = _minimum_paid_amount(expected_amount)

    try:
        # getTransaction over the health-checked Solana RPC pool (fails over on transport error;
        # AllEndpointsDown / RpcError fall through to the except below → fail closed).
        result = pool.call(
            "getTransaction",
            [tx_hash, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}],
        )

        if result is None:
            return {"verified": False, "error": "Transaction not found on Solana"}

        tx_data = result
        meta = tx_data.get("meta") or {}
        if meta.get("err") is not None:
            return {"verified": False, "error": f"Transaction failed on Solana: {meta['err']}"}

        tx_obj = tx_data.get("transaction") or {}
        message = tx_obj.get("message") or {}
        account_keys = message.get("accountKeys") or []
        status_result = pool.call("getSignatureStatuses", [[tx_hash], {"searchTransactionHistory": True}])
        statuses = (status_result or {}).get("value") or []
        status = statuses[0] if len(statuses) == 1 and isinstance(statuses[0], dict) else {}
        if status.get("err") is not None:
            return {"verified": False, "error": "Transaction failed on Solana"}
        confirmations = _solana_confirmations(status)
        slot = tx_data.get("slot", 0)
        from_addr = ""
        if account_keys:
            first = account_keys[0]
            from_addr = first.get("pubkey", "") if isinstance(first, dict) else str(first)

        if token in ("USDC", "USDT"):
            mint = SOLANA_USDC_MINT if token == "USDC" else ""
            if not mint:
                return {"verified": False, "error": f"Solana SPL verification not configured for {token}"}
            amount_received = _solana_token_balance_delta(meta, expected_recipient, mint)
            if amount_received is None or amount_received < min_amount:
                return {
                    "verified": False,
                    "error": (
                        f"Insufficient {token} transfer to {expected_recipient}. "
                        f"Expected ≥{expected_amount}, got {amount_received}"
                    ),
                }
            if not _confirmations_sufficient(confirmations):
                return {
                    "verified": False,
                    "pending": True,
                    "confirmations": confirmations,
                    "error": f"Awaiting confirmations ({confirmations}/{MIN_CONFIRMATIONS})",
                }
            # The fee payer can sponsor somebody else's token transfer. The claim
            # must instead be signed by an actual debited owner who signed the tx.
            signers = {a.get("pubkey") for a in account_keys
                       if isinstance(a, dict) and a.get("signer") is True}
            owners = {a.get("owner") for a in meta.get("preTokenBalances", [])
                      if a.get("mint") == mint and a.get("owner") in signers}
            payers = [owner for owner in owners
                      if _solana_token_balance_delta(meta, owner, mint) <= -min_amount]
            if len(payers) != 1:
                return {"verified": False, "error": "Cannot identify a single signed token payer"}
            from_addr = payers[0]
            return {
                "verified": True,
                "confirmations": confirmations,
                "from": from_addr,
                "to": expected_recipient,
                "amount": amount_received,
                "token": token,
                "block_number": slot,
            }

        # Native SOL
        post_balances = meta.get("postBalances") or []
        pre_balances = meta.get("preBalances") or []
        recipient_idx = -1
        for i, acct in enumerate(account_keys):
            pubkey = acct.get("pubkey", "") if isinstance(acct, dict) else str(acct)
            if pubkey == expected_recipient:
                recipient_idx = i
                break

        if recipient_idx < 0:
            return {
                "verified": False,
                "error": f"Recipient {expected_recipient} not found in transaction accounts",
            }

        if recipient_idx >= len(post_balances) or recipient_idx >= len(pre_balances):
            return {
                "verified": False,
                "error": "Could not read recipient balance change for this transaction",
            }

        amount_lamports = int(post_balances[recipient_idx]) - int(pre_balances[recipient_idx])
        if amount_lamports <= 0:
            return {
                "verified": False,
                "error": f"No SOL credited to {expected_recipient}",
            }

        amount_sol = amount_lamports / 1_000_000_000
        if amount_sol < min_amount:
            return {
                "verified": False,
                "error": (
                    f"Insufficient SOL. Expected ≥{expected_amount}, got {amount_sol} SOL"
                ),
            }

        # The first account is the transaction fee payer, not necessarily the
        # wallet that funded this transfer. Bind the claim to the one signed
        # account whose balance actually decreased by at least the quoted amount.
        signed_accounts = []
        for index, acct in enumerate(account_keys):
            if not isinstance(acct, dict) or not acct.get("signer"):
                continue
            if index >= len(pre_balances) or index >= len(post_balances):
                continue
            delta_sol = (int(post_balances[index]) - int(pre_balances[index])) / 1_000_000_000
            if delta_sol <= -min_amount:
                signed_accounts.append(acct.get("pubkey", ""))
        if len(signed_accounts) != 1:
            return {"verified": False, "error": "Cannot identify a single signed SOL payer"}
        from_addr = signed_accounts[0]

        if not _confirmations_sufficient(confirmations):
            return {
                "verified": False,
                "pending": True,
                "confirmations": confirmations,
                "error": f"Awaiting confirmations ({confirmations}/{MIN_CONFIRMATIONS})",
            }

        return {
            "verified": True,
            "confirmations": confirmations,
            "from": from_addr,
            "to": expected_recipient,
            "amount": amount_sol,
            "token": "SOL",
            "block_number": slot,
        }

    except Exception as exc:
        logger.warning("Solana verification error (%s)", type(exc).__name__)
        return {"verified": False, "unavailable": True, "error": "Solana verification failed (RPC error)"}


# ═════════════════════════════════════════════════════════════════════════════
# API endpoints
# ═════════════════════════════════════════════════════════════════════════════

@router.post("/create")
async def create_payment(body: CreatePaymentRequest, authorization: Optional[str] = Header(default=None)):
    """Create a payment for a product.

    Returns the fixed wallet address the user must send funds to,
    along with the expected amount and token.
    """
    from core.crypto_config import crypto_enabled

    # Real on-chain crypto payments are an external-blockchain feature. With crypto
    # OFF (the default) we never create one — products are delivered free / via the
    # internal UNI ledger. No recipient is required when off (no false 503).
    if not crypto_enabled():
        raise HTTPException(
            status_code=503,
            detail="Crypto payments are disabled (AIFACTORY_CRYPTO_ENABLED=0). "
                   "Set it to 1 to accept on-chain payments.",
        )
    payment_id = f"pay-{uuid.uuid4().hex}"
    customer_id = None
    customer_email = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1].strip()
        payload = commerce.decode_token(token)
        if payload:
            customer_id = payload.get("sub")
            customer_email = payload.get("email")
    if not customer_id or not customer_email:
        raise HTTPException(status_code=401, detail="Customer authentication required")

    currency = body.token
    if currency not in CHECKOUT_TOKENS.get(body.chain, ()):
        raise HTTPException(
            status_code=400,
            detail=f"Checkout does not support {currency} on {body.chain}. Choose an available network and token.",
        )

    # Authoritative catalog price — ignore any client-supplied amount.
    price = _catalog_checkout_usdt(body.product_id)

    # Fail loudly when the settlement wallet is unset / a placeholder, so we never
    # hand the customer a burn address to send funds to (F1).
    wallet_address = _ensure_recipient_configured(
        body.chain, _get_address_for_chain(body.chain)
    )

    ref = (body.referral_source or "").strip()[:128] or None

    payment = {
        "payment_id": payment_id,
        "product_id": body.product_id,
        "amount": price,
        "currency": currency,
        "chain": body.chain,
        "wallet_address": wallet_address,
        "status": "pending",
        "customer_id": customer_id,
        "customer_email": customer_email,
        "created_at": time.time(),
        "expires_at": time.time() + 3600,  # 1 hour
        "referral_source": ref,
        "site": resolve_public_site_url(),
        "quote_version": 1,
    }
    payment["quote_seal"] = _quote_seal(payment)

    _pending_payments[payment_id] = payment
    _persist_pending_payment(payment_id)
    logger.info(f"Created payment {payment_id}: {price} {payment['currency']} on {body.chain}")

    return {key: value for key, value in payment.items() if key not in ("quote_seal", "quote_version")}


def _completed_checkout(payment_id: str, customer: dict, tx_hash: str | None = None) -> dict:
    record = commerce.completed_checkout(payment_id, str(customer.get("sub") or ""))
    if not record:
        raise HTTPException(status_code=404, detail="Payment not found")
    if tx_hash is not None and canonical_tx_hash(tx_hash) != canonical_tx_hash(record["tx_hash"]):
        raise HTTPException(status_code=409, detail="Payment was confirmed with another transaction")
    return {**record, "status": "confirmed"}


@router.get("/status/{payment_id}")
async def payment_status(payment_id: str, customer: dict = Depends(require_customer)):
    """Check the current status of a payment (customer must own the payment)."""
    _refresh_pending_payments()
    payment = _pending_payments.get(payment_id)
    if not payment:
        return _completed_checkout(payment_id, customer)
    owner = str(payment.get("customer_id") or "").strip()
    caller = str(customer.get("sub") or "").strip()
    if not owner or owner != caller:
        raise HTTPException(status_code=403, detail="Payment does not belong to this customer")
    return {
        "payment_id": payment_id,
        "status": payment.get("status"),
        "product_id": payment.get("product_id"),
        "amount": payment.get("amount"),
        "currency": payment.get("currency"),
        "chain": payment.get("chain"),
        "expires_at": payment.get("expires_at"),
        "tx_hash": payment.get("tx_hash"),
        "confirmed_at": payment.get("confirmed_at"),
        "confirmations": payment.get("confirmations"),
        "order_id": payment.get("order_id"),
        "license_key": payment.get("license_key") if payment.get("status") == "confirmed" else None,
    }


@router.get("/proof/{payment_id}")
async def payment_proof(payment_id: str, tx_hash: str = Query(..., max_length=128),
                        customer: dict = Depends(require_customer)):
    _refresh_pending_payments()
    payment = _pending_payments.get(payment_id)
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    if not payment.get("customer_id") or payment["customer_id"] != customer.get("sub"):
        raise HTTPException(status_code=403, detail="Payment does not belong to this customer")
    if not payment.get("wallet_address"):
        raise HTTPException(status_code=409, detail="Legacy payment lacks a recipient quote; contact support")
    if not payment.get("site"):
        # Pin the site the message names, so confirm rebuilds exactly what was signed.
        async with _checkout_update(payment_id):
            payment = _pending_payments.get(payment_id)
            if payment is None:
                raise HTTPException(status_code=404, detail="Payment not found")
            if not payment.get("site"):
                payment["site"] = resolve_public_site_url()
                _persist_pending_payment(payment_id)
    try:
        return {"message": claim_message(payment, tx_hash), "chain": payment["chain"]}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _hold_for_review(payment: dict, tx_hash: str, payer: str, reason: str) -> dict:
    """Keep a paid-but-unproven claim where an operator can find and release it.

    Some buyers cannot sign at all: an exchange withdrawal, or a router contract as
    the token sender. Refusing them with no record left them paid and stranded.
    Returns the refusal detail, which tells the buyer exactly what to do next.
    """
    payment["claim_review"] = {
        "tx_hash": tx_hash, "payer": payer, "reason": reason, "requested_at": time.time(),
    }
    _pending_payments[payment["payment_id"]] = payment
    _persist_pending_payment(payment["payment_id"])
    who = f"the wallet that sent it ({payer})" if payer else "the wallet that sent it"
    return {
        "message": "Sign the checkout ownership message with the paying wallet",
        "payer": payer,
        "recovery": (
            f"Sign with {who}; smart contract wallets are supported. If that wallet "
            f"cannot sign messages (for example an exchange withdrawal), contact support "
            f"with payment {payment['payment_id']} and transaction {tx_hash}. Your "
            "transfer has not been used, and an operator can verify it and release "
            "your license."
        ),
    }


@router.post("/confirm/{payment_id}")
async def confirm_payment(
    payment_id: str,
    body: ConfirmPaymentRequest,
    customer: dict = Depends(require_customer),
    test_confirmations: Optional[int] = Query(None, ge=0, le=128),
):
    """Confirm a payment by verifying the transaction on-chain.

    The backend queries the respective blockchain's public RPC to:
    - Fetch the transaction by hash
    - Verify the recipient address matches the fixed address
    - Verify the transferred amount meets or exceeds the expected amount
    - Verify the transaction receipt status is 1 (success)
    - Verify the payer signed the claim (EIP-191, or EIP-1271 for a contract wallet)
    """
    return await _confirm_payment(payment_id, body.tx_hash, body.payer_signature,
                                  customer, test_confirmations)


async def _confirm_payment(
    payment_id: str,
    tx_hash: str,
    payer_signature: str,
    customer: dict,
    test_confirmations: Optional[int],
    operator: Optional[dict] = None,
):
    """Verify, claim and fulfil one checkout. ``operator`` replaces the payer signature
    with an admin's review; every other check (quote, chain, single use) still applies."""
    from core.crypto_config import crypto_enabled

    if not crypto_enabled():
        raise HTTPException(
            status_code=503,
            detail="Crypto payments are disabled (AIFACTORY_CRYPTO_ENABLED=0).",
        )
    tx_hash = tx_hash.strip()
    if not tx_hash:
        raise HTTPException(status_code=400, detail="Transaction hash is required")

    _refresh_pending_payments()
    payment = _pending_payments.get(payment_id)
    if not payment:
        return _completed_checkout(payment_id, customer, tx_hash)

    if not payment.get("customer_id") or payment["customer_id"] != customer.get("sub"):
        raise HTTPException(status_code=403, detail="Payment does not belong to this customer")
    try:
        tx_hash = checkout_tx_hash(payment["chain"], tx_hash)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    use_stub = test_confirmations is not None and payment_verify_stub_enabled()

    lock = _confirm_locks.setdefault(payment_id, asyncio.Lock())
    async with lock, _checkout_update(payment_id):
        payment = _pending_payments.get(payment_id)
        if not payment:
            return _completed_checkout(payment_id, customer, tx_hash)

        if not use_stub and operator is None and not payer_signature:
            raise HTTPException(status_code=400, detail=_hold_for_review(payment, tx_hash, "", "no_signature"))
        if operator is not None:
            reviewed = canonical_tx_hash((payment.get("claim_review") or {}).get("tx_hash"))
            if reviewed != tx_hash:
                raise HTTPException(status_code=409, detail="Reviewed transfer changed; refresh the claim")

        # The request lock owns the in-flight attempt. Do not persist an
        # unleased "confirming" state: a process exit must leave a retryable quote.
        if payment["status"] in ("confirming", "confirmed"):
            payment["status"] = "pending_confirmation" if payment.get("tx_hash") else "pending"
        prior_status = payment["status"]
        if "quote_version" in payment or "quote_seal" in payment:
            if payment.get("quote_version") != 1 or not hmac.compare_digest(
                    str(payment.get("quote_seal") or ""), _quote_seal(payment, create_key=False)):
                raise HTTPException(status_code=400, detail="Stored payment amount or quote is invalid")

        chain = payment["chain"]
        token = payment["currency"]
        # Use the price quoted to the customer at creation time — never recompute from
        # the live catalog, or a mid-flight price change would let us charge a different
        # amount than was quoted (F6). Fall back to a recompute only for legacy rows that
        # predate persisting the amount.
        amount = payment.get("amount")
        if amount is None:
            amount = _catalog_checkout_usdt(payment["product_id"])
            payment["amount"] = amount
        try:
            amount = float(amount)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail="Stored payment amount is invalid") from exc
        if not math.isfinite(amount) or amount <= 0:
            raise HTTPException(status_code=400, detail="Stored payment amount is invalid")
        # The recipient must be a real, configured wallet even on the verify path (F1).
        expected_recipient = _ensure_recipient_configured(
            chain, payment.get("wallet_address") or _get_address_for_chain(chain))
        payment.setdefault("wallet_address", expected_recipient)

        # Already canonicalised by checkout_tx_hash above (base58 is case-sensitive).
        tx_hash_clean = tx_hash

        existing_order = commerce.get_order_by_tx_hash(tx_hash_clean)
        if existing_order:
            if existing_order.get("payment_id") == payment_id:
                _complete_checkout(payment, existing_order, tx_hash_clean)
                return {
                    "status": "confirmed",
                    "payment_id": payment_id,
                    "tx_hash": tx_hash_clean,
                    "order_id": existing_order["id"],
                    "license_key": existing_order["license_key"],
                    "message": "Payment was already confirmed.",
                }
            payment["status"] = "pending"
            _pending_payments[payment_id] = payment
            _persist_pending_payment(payment_id)
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Transaction hash already used for another order",
                    "existing_payment_id": existing_order.get("payment_id"),
                },
            )

        if prior_status == "pending_confirmation":
            if payment.get("tx_hash") and canonical_tx_hash(payment["tx_hash"]) != tx_hash_clean:
                payment["status"] = "pending_confirmation"
                _pending_payments[payment_id] = payment
                _persist_pending_payment(payment_id)
                raise HTTPException(
                    status_code=400,
                    detail="This payment is awaiting confirmations for a different transaction hash",
                )
        elif payment.get("tx_hash"):
            if canonical_tx_hash(payment["tx_hash"]) != tx_hash_clean:
                payment["status"] = prior_status
                _pending_payments[payment_id] = payment
                _persist_pending_payment(payment_id)
                raise HTTPException(
                    status_code=400,
                    detail="Transaction hash does not match the one submitted earlier",
                )

        # ── On-chain verification ────────────────────────────────────────────
        try:
            if use_stub:
                result = _stub_verify_result(test_confirmations)
            elif chain == "solana":
                result = _verify_solana_transaction(
                    tx_hash=tx_hash_clean,
                    expected_recipient=expected_recipient,
                    expected_amount=amount,
                    expected_token=token,
                )
            elif chain in RPC_ENDPOINTS:
                result = _verify_evm_transaction(
                    chain=chain,
                    tx_hash=tx_hash_clean,
                    expected_recipient=expected_recipient,
                    expected_amount=amount,
                    expected_token=token,
                )
            else:
                result = {
                    "verified": False,
                    "error": f"Chain '{chain}' does not support on-chain verification yet",
                }
            if not isinstance(result, dict):
                raise ValueError("Invalid payment verifier response")
        except Exception as exc:
            logger.warning("Blockchain verification failed for payment %s (%s)", payment_id, type(exc).__name__)
            raise HTTPException(status_code=503, detail=(
                "Blockchain verification is temporarily unavailable; retry this payment with the same transaction ID."
            )) from exc

        if not result.get("verified"):
            if result.get("unavailable"):
                raise HTTPException(status_code=503, detail=(
                    "Blockchain verification is temporarily unavailable; retry this payment with the same transaction ID."
                ))
            if result.get("pending"):
                payment["status"] = "pending_confirmation"
                payment["tx_hash"] = tx_hash_clean
                payment["pending_since"] = payment.get("pending_since") or time.time()
                payment["last_verification"] = {
                    "confirmations": result.get("confirmations", 0),
                    "required_confirmations": MIN_CONFIRMATIONS,
                }
                _pending_payments[payment_id] = payment
                _persist_pending_payment(payment_id)
                raise HTTPException(
                    status_code=409,
                    detail={
                        "message": "Payment verified but awaiting block confirmations",
                        "status": "pending_confirmation",
                        "confirmations": result.get("confirmations", 0),
                        "required_confirmations": MIN_CONFIRMATIONS,
                        "error": result.get("error"),
                    },
                )
            payment["status"] = "failed"
            payment["failed_at"] = time.time()
            payment["failure_reason"] = result.get("error", "verification_failed")
            _pending_payments[payment_id] = payment
            _persist_pending_payment(payment_id)
            raise HTTPException(
                status_code=400,
                detail={
                    "message": "On-chain verification failed",
                    "error": result.get("error", "Unknown verification error"),
                },
            )

        payer = str(result.get("from") or "")
        if operator is None and not use_stub and not verify_claim(
                payment, tx_hash_clean, payer_signature, payer,
                contract_check=lambda who, digest, sig: _contract_wallet_accepts(chain, who, digest, sig)):
            payment["status"] = prior_status
            raise HTTPException(status_code=403, detail={
                **_hold_for_review(payment, tx_hash_clean, payer, "signature_refused"),
                "message": "Payer signature does not authorize this checkout",
            })

        # An API outage may outlast the quote. Honor an on-time transfer at the
        # issued price; a late or unprovable payment stays visible for review.
        expiry = float(payment.get("expires_at") or 0)
        if operator is None and not use_stub and expiry and time.time() > expiry:
            paid_at = _payment_block_time(chain, result)
            if paid_at is None or paid_at > expiry:
                reason = "quote_payment_time_unknown" if paid_at is None else "quote_paid_after_expiry"
                detail = _hold_for_review(payment, tx_hash_clean, payer, reason)
                detail["message"] = "Expired quote requires payment-time review; contact support with this payment id"
                raise HTTPException(status_code=409, detail=detail)

        # One transfer, one purchase, across every door: a transfer that already funded
        # a channel or paid an invoke verifies here just as well, so claim it in the
        # registry those doors use before creating anything.
        try:
            transfer = claim_transfer(chain=chain, tx_hash=tx_hash_clean, door=DOOR_CHECKOUT,
                                      claim_id=payment_id, amount_usd=amount, orders=commerce)
        except Exception:
            # An unreadable claim store must refuse, not leave the quote stuck "confirming".
            logger.exception("Transfer claim failed for payment %s", payment_id)
            transfer = {"ok": False, "error": "deposit_registry_unavailable"}
        if not transfer.get("ok"):
            unavailable = transfer.get("error") == "deposit_registry_unavailable"
            payment["status"] = prior_status if unavailable else "pending"
            _pending_payments[payment_id] = payment
            _persist_pending_payment(payment_id)
            if unavailable:
                raise HTTPException(status_code=503, detail=(
                    "Payment claims are temporarily unavailable; your transfer has not been "
                    "used. Try again shortly."))
            raise HTTPException(status_code=409, detail={
                "message": "Transaction already used to pay for something else",
                "used_at": (transfer.get("claim") or {}).get("stack"),
            })

        # Keep the transfer pinned while fulfilling. The claim is retained on an
        # ambiguous write failure: the same checkout can retry it, other doors cannot.
        payment["status"] = "pending_confirmation"
        payment["tx_hash"] = tx_hash_clean
        payment["verification"] = {
            "confirmations": result.get("confirmations", 0),
            "from": result.get("from", ""),
            "block_number": result.get("block_number", 0),
        }
        _persist_pending_payment(payment_id)

        try:
            order = commerce.create_order_and_license(
                customer_id=payment["customer_id"],
                customer_email=payment["customer_email"],
                payment_id=payment_id,
                product_id=payment["product_id"],
                amount=payment["amount"],
                currency=payment["currency"],
                tx_hash=tx_hash_clean,
                referral_source=payment.get("referral_source"),
            )
        except TxHashAlreadyUsedError as exc:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Transaction hash already used for another order",
                    "existing_payment_id": exc.existing_payment_id,
                },
            ) from exc
        except Exception as exc:
            # A response can be lost after commit. Releasing the claim here would
            # permit another door to spend a transfer whose outcome is unknown.
            logger.exception("Order fulfilment failed for payment %s", payment_id)
            raise HTTPException(status_code=503, detail=(
                "Payment fulfilment is temporarily unavailable; retry with the same transaction ID."
            )) from exc

        # This transfer paid for the license above. Crediting it as spendable
        # UNI as well would sell two purchases for one deposit. Wallet funding
        # has its own single-use /api/uni/topup/confirm door.

        payment["confirmed_at"] = time.time()
        _complete_checkout(payment, order, tx_hash_clean)

        logger.info(
            f"Payment {payment_id} confirmed via on-chain: "
            f"tx={tx_hash_clean}, confirmations={result.get('confirmations', 0)}"
        )
        if operator is not None:
            logger.warning("Payment %s released by operator %s without a payer signature (tx %s, payer %s)",
                           payment_id, operator.get("sub") or operator.get("username"), tx_hash_clean, payer)

        return {
            "status": "confirmed",
            "payment_id": payment_id,
            "tx_hash": tx_hash_clean,
            "confirmations": result.get("confirmations", 0),
            "order_id": order["id"],
            "license_key": order["license_key"],
            "message": "Payment verified on-chain! Your license is now active.",
        }


# ── Operator review: paid buyers who cannot sign ─────────────────────────────
# An exchange withdrawal or a router contract cannot sign the ownership message, so
# the buyer's quote is held (see _hold_for_review) and an admin releases it here after
# checking the buyer's evidence out of band. The release goes through the same
# confirm path: the quote, recipient, amount, confirmations and single-use claim are
# all re-checked on chain; only the payer signature is replaced by the admin's word.


def _require_payment_admin(admin: dict = Depends(require_admin_with_rbac)) -> dict:
    """Admin+ only: a release hands out a paid license on the operator's judgement."""
    if normalize_role(admin.get("role")) not in (AdminRole.ADMIN, AdminRole.SUPER_ADMIN):
        raise HTTPException(status_code=403, detail="admin role required to release payment claims")
    return admin


@router.get("/admin/claims")
async def list_claim_reviews(admin: dict = Depends(_require_payment_admin)):
    """Quotes whose buyer paid but could not prove it with a signature."""
    _refresh_pending_payments()
    claims = [
        {key: p.get(key) for key in ("payment_id", "customer_id", "customer_email", "product_id",
                                     "amount", "currency", "chain", "wallet_address", "claim_review")}
        for p in _pending_payments.values()
        if p.get("claim_review") and p.get("status") != "confirmed"
    ]
    claims.sort(key=lambda c: c["claim_review"].get("requested_at") or 0)
    return {"claims": claims, "count": len(claims)}


@router.post("/admin/claims/{payment_id}/approve")
async def approve_claim_review(payment_id: str, body: ConfirmPaymentRequest,
                               admin: dict = Depends(_require_payment_admin)):
    """Release a held quote against ``body.tx_hash`` after reviewing the buyer's evidence."""
    _refresh_pending_payments()
    payment = _pending_payments.get(payment_id)
    if not payment or not payment.get("claim_review"):
        raise HTTPException(status_code=404, detail="No held claim for this payment")
    return await _confirm_payment(payment_id, body.tx_hash, "", {"sub": payment.get("customer_id")},
                                  None, operator=admin)


@router.get("/chains")
async def get_supported_chains():
    """Return the list of supported blockchain networks and tokens."""
    return {
        "chains": SUPPORTED_CHAINS,
        "testnet": payment_testnet_enabled(),
        "verify_stub": payment_verify_stub_enabled(),
        "min_confirmations": MIN_CONFIRMATIONS,
    }
