"""
AI Market Protocol API (production pilot)
=========================================
Discovery + on-chain settlement confirmation + entitlement activation.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, Header, HTTPException, Depends

from core.paths import (
    ai_market_integrations_log_path,
    pipeline_json_path,
    store_licenses_path,
)
from web.backend.api import payment as payment_api
from web.backend.schemas.api_requests import (
    AiMarketCapabilityInvokeRequest,
    AiMarketSearchRequest,
    AiMarketSettlementConfirmRequest,
)
from web.backend.services.ai_market_protocol.channels import claim_transfer, release_transfer
from web.backend.services.commerce import CommerceService, TxHashAlreadyUsedError
from web.backend.services.payment_claim import DOOR_PILOT, checkout_tx_hash, claim_message, verify_claim
from web.backend.services.storefront_pricing import (
    checkout_usdt_from_sales_file,
    pilot_settlement_price_usdt,
)

router = APIRouter(prefix="/ai-market", tags=["ai-market"])
commerce = CommerceService()

from web.backend.api.ai_market_protocol_v1 import router as ai_market_v1_router  # noqa: E402
from web.backend.api.ai_market_protocol_v2 import router as ai_market_v2_router  # noqa: E402
from web.backend.api.ai_market_sites import router as ai_market_sites_router  # noqa: E402

router.include_router(ai_market_v1_router)
router.include_router(ai_market_v2_router)
router.include_router(ai_market_sites_router)

# Note: the root-level routes — `/.well-known/ai-market.json` and the
# `/capabilities/{product}/{cap}/invoke` surface — are NOT included here
# because they live at the root path (no `/ai-market` prefix). They are
# mounted separately in `web/backend/main.py` directly from
# `ai_market_protocol_v1` (see `ai_market_wellknown_router` / `ai_market_capabilities_router`).


from web.backend.services.customer_auth import decode_customer, require_customer


def _pilot_config() -> dict[str, str]:
    chain = os.environ.get("AIFACTORY_AI_MARKET_CHAIN", "base").strip().lower() or "base"
    token = os.environ.get("AIFACTORY_AI_MARKET_TOKEN", "USDT").strip().upper() or "USDT"
    contract = os.environ.get("AIFACTORY_AI_MARKET_CONTRACT", "").strip()
    return {
        "chain": chain,
        "token": token,
        "contract": contract,
        "entitlement_ttl_days": str(int(os.environ.get("AIFACTORY_AI_MARKET_ENTITLEMENT_DAYS", "30"))),
    }


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


async def _fanout_external_integrations(event: dict[str, Any]) -> list[dict[str, Any]]:
    urls = [
        os.environ.get("AIFACTORY_AI_MARKET_WEBHOOK_1", "").strip(),
        os.environ.get("AIFACTORY_AI_MARKET_WEBHOOK_2", "").strip(),
    ]
    urls = [u for u in urls if u]
    results: list[dict[str, Any]] = []
    for url in urls:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(url, json=event)
            results.append({"url": url, "status_code": resp.status_code, "ok": resp.status_code < 300})
        except Exception as exc:
            results.append({"url": url, "ok": False, "error": str(exc)})
    _append_jsonl(
        ai_market_integrations_log_path(),
        {"time": time.time(), "event": event, "results": results},
    )
    return results


def _read_pipeline_products() -> dict[str, Any]:
    p = pipeline_json_path()
    if not p.exists():
        return {}
    try:
        j = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}
    products = j.get("products") if isinstance(j, dict) else {}
    return products if isinstance(products, dict) else {}


@router.get("/products")
async def list_products():
    products = _read_pipeline_products()
    out: list[dict[str, Any]] = []
    for pid, p in products.items():
        state = str((p or {}).get("state") or "").upper()
        if state not in {"COMPLETED", "DEPLOYED_PRODUCTION"}:
            continue
        caps = []
        try:
            from web.backend.services.ai_market_protocol.catalog import list_capabilities

            caps = [
                {"id": c["capability_id"], "product_id": pid, "price_per_call_usd": c["price_per_call_usd"]}
                for c in list_capabilities()
                if c["product_id"] == pid
            ]
        except Exception:
            caps = []
        out.append(
            {
                "id": pid,
                "name": str((p or {}).get("name") or f"Product {pid[:8]}"),
                "description": str((p or {}).get("idea") or ""),
                "category": str((p or {}).get("category") or "uncategorized"),
                "tags": (p or {}).get("tags") or [],
                "capabilities": caps,
                "pricing": {},
                "license": {},
                "quality": {},
                "crypto_support": {"pilot_enabled": True, **_pilot_config()},
            }
        )
    return {"products": out, "count": len(out), "protocol_version": "v0"}


@router.get("/products/{product_id}")
async def get_product(product_id: str):
    products = _read_pipeline_products()
    p = products.get(product_id) or {}
    # Populate the product's capabilities from the catalog — the detail endpoint
    # previously always returned [], unlike the list endpoint.
    caps = []
    try:
        from web.backend.services.ai_market_protocol.catalog import list_capabilities

        caps = [
            {
                "id": c["capability_id"],
                "product_id": product_id,
                "price_per_call_usd": c["price_per_call_usd"],
            }
            for c in list_capabilities()
            if c["product_id"] == product_id
        ]
    except Exception:
        caps = []
    return {
        "product": {
            "id": product_id,
            "name": str(p.get("name") or f"Product {product_id[:8]}"),
            "description": str(p.get("idea") or ""),
            "category": str(p.get("category") or "uncategorized"),
            "tags": p.get("tags") or [],
            "capabilities": caps,
            # pricing/license/quality are reserved for a later protocol version and
            # intentionally empty in v0 (returned empty, never fabricated).
            "pricing": {},
            "license": {},
            "quality": {},
            "crypto_support": {"pilot_enabled": True, **_pilot_config()},
        },
        "protocol_version": "v0",
    }


@router.post("/products/search")
async def search_products(body: AiMarketSearchRequest):
    products = _read_pipeline_products()
    query = body.task_description.lower()
    out: list[dict[str, Any]] = []
    for pid, p in products.items():
        state = str((p or {}).get("state") or "").upper()
        if state not in {"COMPLETED", "DEPLOYED_PRODUCTION"}:
            continue
        idea = str((p or {}).get("idea") or "")
        score = 0.0
        if query and query in idea.lower():
            score = 0.95
        elif query:
            tokens = [x for x in query.split() if x]
            hits = sum(1 for t in tokens if t in idea.lower())
            score = hits / max(1, len(tokens))
        if score > 0:
            out.append({"product_id": pid, "score": round(score, 3), "reasoning": ["keyword_match"]})
    out.sort(key=lambda x: x["score"], reverse=True)
    return {"matches": out[:20], "protocol_version": "v0"}


@router.get("/pilot/config")
async def get_pilot_config():
    cfg = _pilot_config()
    return {"pilot": {"enabled": True, **cfg}, "protocol_version": "v0"}


@router.get("/embed/{product_id}")
async def get_embed_config(product_id: str):
    """Config for aimarket.js embed widgets on external sites."""
    products = _read_pipeline_products()
    p = products.get(product_id) or {}
    state = str((p or {}).get("state") or "").upper()
    if state not in {"COMPLETED", "DEPLOYED_PRODUCTION"}:
        raise HTTPException(status_code=404, detail="product not available for embed")
    return {
        "product_id": product_id,
        "name": str(p.get("name") or p.get("idea") or product_id)[:120],
        "default_price": str(
            checkout_usdt_from_sales_file(product_id)
        ),
        "script_path": "/aimarket.js",
        "settlement_path": "/ai-market/pilot/settlement/confirm",
        "protocol_version": "v0",
    }


@router.post("/pilot/settlement/confirm")
async def confirm_pilot_settlement(
    body: AiMarketSettlementConfirmRequest,
    authorization: str | None = Header(default=None),
):
    """
    Production pilot: single chain/token/contract settlement confirmation.
    On success creates order + license entitlement.

    Same proof as checkout. A transfer's hash is public (mempool, explorers), so a
    matching recipient and amount says nothing about who is asking. This door used to
    hand an anonymous caller a license for any paid transfer, front-running the buyer's
    own checkout and leaving them with a 409. Now the caller must be a signed-in
    customer, and the wallet that paid must sign a server-built message naming that
    customer, this product and this transaction. A request without ``payer_signature``
    is answered with that message as ``challenge``. The transfer is then spent through
    the same single-use claim every other door takes.
    """
    cfg = _pilot_config()
    chain = (body.chain or cfg["chain"]).strip().lower()
    token = (body.token or cfg["token"]).strip().upper()
    contract = (body.contract_address or "").strip()
    product_id = body.product_id

    auth_payload = decode_customer(authorization)
    if not auth_payload:
        raise HTTPException(
            status_code=401,
            detail="Sign in first: a pilot license is bound to a customer account and to a "
                   "signature from the wallet that paid",
        )
    customer_id = str(auth_payload.get("sub") or "").strip()
    customer_email = str(auth_payload.get("email") or "").strip()
    if not customer_id or not customer_email:
        raise HTTPException(status_code=401, detail="Customer token missing identity claims")
    # Reject mismatched identity in the body (prevents impersonation attempts).
    if body.customer_id and body.customer_id.strip() and body.customer_id.strip() != customer_id:
        raise HTTPException(status_code=403, detail="customer_id does not match authenticated customer")
    if body.customer_email and body.customer_email.strip().lower() != customer_email.lower():
        raise HTTPException(status_code=403, detail="customer_email does not match authenticated customer")
    try:
        # One key per transfer: a bare or upper-case hash is the same transaction.
        tx_hash = checkout_tx_hash(chain, body.tx_hash)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    wallet = body.wallet_address or ""
    try:
        amount = pilot_settlement_price_usdt(product_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    tx_existing = commerce.get_order_by_tx_hash(tx_hash)
    if tx_existing is not None:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Transaction hash already used for another order",
                "existing_payment_id": tx_existing.get("payment_id"),
            },
        )

    if chain != cfg["chain"] or token != cfg["token"]:
        raise HTTPException(status_code=400, detail=f"pilot supports only {cfg['chain']} + {cfg['token']}")
    if cfg["contract"] and contract.lower() != cfg["contract"].lower():
        raise HTTPException(status_code=400, detail="contract_address does not match pilot contract")
    recipient = payment_api._ensure_recipient_configured(chain, payment_api._get_address_for_chain(chain))
    payment_id = f"aimarket-{tx_hash[:24]}"
    claim_id = f"{payment_id}:{customer_id}"
    # The quote the payer signs, in checkout's own claim format.
    quote = {"payment_id": payment_id, "customer_id": customer_id, "product_id": product_id,
             "chain": chain, "currency": token, "amount": amount, "wallet_address": recipient}
    challenge = claim_message(quote, tx_hash)
    if not body.payer_signature:
        raise HTTPException(status_code=400, detail={
            "message": "Sign this challenge with the wallet that paid and resend it as payer_signature",
            "challenge": challenge,
        })
    if chain == "solana":
        verify = payment_api._verify_solana_transaction(
            tx_hash=tx_hash,
            expected_recipient=recipient,
            expected_amount=amount,
            expected_token=token,
        )
    else:
        verify = payment_api._verify_evm_transaction(
            chain=chain,
            tx_hash=tx_hash,
            expected_recipient=recipient,
            expected_amount=amount,
            expected_token=token,
        )
    if not verify.get("verified"):
        raise HTTPException(status_code=400, detail=f"on-chain verification failed: {verify.get('error')}")
    if not verify_claim(
            quote, tx_hash, body.payer_signature, str(verify.get("from") or ""),
            contract_check=lambda who, digest, sig: payment_api._contract_wallet_accepts(chain, who, digest, sig)):
        raise HTTPException(status_code=403, detail={
            "message": "payer_signature was not made by the wallet that sent this transfer",
            "challenge": challenge,
        })
    transfer = claim_transfer(chain=chain, tx_hash=tx_hash, door=DOOR_PILOT, claim_id=claim_id,
                              amount_usd=amount, orders=commerce)
    if not transfer.get("ok"):
        if transfer.get("error") == "deposit_registry_unavailable":
            raise HTTPException(status_code=503, detail="payment claims are temporarily unavailable; retry shortly")
        raise HTTPException(status_code=409, detail="Transaction already used to pay for something else")
    try:
        order = commerce.create_order_and_license(
            customer_id=customer_id,
            customer_email=customer_email,
            payment_id=payment_id,
            product_id=product_id,
            amount=amount,
            currency=token,
            tx_hash=tx_hash,
        )
    except Exception as exc:
        # Nothing was delivered, so the transfer is given back.
        release_transfer(chain=chain, tx_hash=tx_hash, door=DOOR_PILOT, claim_id=claim_id)
        if isinstance(exc, TxHashAlreadyUsedError):
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Transaction hash already used for another order",
                    "existing_payment_id": exc.existing_payment_id,
                },
            ) from exc
        raise
    event = {
        "type": "ai_market_entitlement_activated",
        "time": time.time(),
        "product_id": product_id,
        "tx_hash": tx_hash,
        "chain": chain,
        "token": token,
        "wallet_address": wallet,
        "customer_id": customer_id,
        "license_key": order.get("license_key"),
    }
    integration_results = await _fanout_external_integrations(event)
    return {
        "status": "entitlement_activated",
        "order_id": order.get("id"),
        "license_key": order.get("license_key"),
        "integration_results": integration_results,
    }


@router.get("/entitlements/{customer_id}")
async def list_entitlements(customer_id: str, payload: dict = Depends(require_customer)):
    # Authorization: a customer may only list their own entitlements.
    # Synthetic anonymous IDs that ``/pilot/settlement/confirm`` issued before it
    # required sign-in (prefix ``aimkt-``) cannot be queried because they have no
    # JWT — that is intentional; the license_key returned at confirm time is the credential.
    if str(payload.get("sub") or "") != customer_id:
        raise HTTPException(status_code=403, detail="forbidden")
    licenses = _read_json(store_licenses_path())
    out = []
    for lic in licenses.values():
        if str(lic.get("customer_id") or "") != customer_id:
            continue
        out.append(
            {
                "license_key": lic.get("license_key"),
                "product_id": lic.get("product_id"),
                "status": lic.get("status"),
                "created_at": lic.get("created_at"),
            }
        )
    return {"customer_id": customer_id, "entitlements": out, "count": len(out)}


@router.post("/capabilities/{product_id}/{capability_id}/invoke")
async def invoke_capability(
    product_id: str,
    capability_id: str,
    body: AiMarketCapabilityInvokeRequest,
    x_ai_market_license: str | None = Header(default=None),
):
    if not x_ai_market_license:
        raise HTTPException(status_code=401, detail="x-ai-market-license header required")
    licenses = _read_json(store_licenses_path())
    lic = licenses.get(x_ai_market_license) or {}
    if not lic or str(lic.get("status") or "").lower() != "active":
        raise HTTPException(status_code=403, detail="license not active")
    if str(lic.get("product_id") or "") != product_id:
        raise HTTPException(status_code=403, detail="license not valid for this product")
    return {
        "product_id": product_id,
        "capability_id": capability_id,
        "status": "ok",
        "result": {
            "message": "Capability invocation accepted in pilot mode",
            "echo": body.input,
        },
    }
