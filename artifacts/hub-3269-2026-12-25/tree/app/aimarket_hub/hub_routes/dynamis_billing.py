"""Meter one buffered Dynamis chat response against the existing buyer ledger."""

import json
import os
import re
import secrets
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import NamedTuple

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from aimarket_hub import credits, deposit_watch, mandates, x402
from aimarket_hub.db_backend import atomic
from aimarket_hub.models import Capability, InvocationStat
from aimarket_hub.outbound_http import safe_request_capped

PATH = "/dynamis/chat/completions"
RELAY = "https://dynamis.modelmarket.dev/v1/internal/billing/chat"
PACK_IDS = ("dynamis-models", "dynamis.chat.pack@v1")
#: Sample requests a buyer might make (representative_queries): hubs rank search by them, ARD registries index them.
PACK_QUERIES = ("one chat answer from an open GPU model", "pay per answer for an LLM with USDC",
                "chat with a model on a community GPU")
PACK_URL = f"{RELAY}/complete"
PACK_TOKENS = 512
PACK_MICRO_USD = 60
# A GPU provider's earnings live in an ordinary publisher account whose payout wallet is the wallet the provider
# announces. Nobody holds its key until the wallet's owner asks for one with a wallet signature (PROVIDER_KEY_PATH);
# withdrawals then use the hub's existing publisher withdrawal API, which pays only that wallet.
PROVIDER_LABEL = "dynamis-provider:"
PROVIDER_KEY_PATH = "/dynamis/provider/key"
PROVIDER_KEY_TTL = 600
TAPE_IDS = ("dynamis.chat@v1", "dynamis")
WALLET = re.compile(r"0x[0-9a-f]{40}")


class PackPublisher(NamedTuple):
    provider_id: str
    wallet: str
    account_id: str


MARKET = "market"
PACK_MAX_RATE = PACK_MICRO_USD * 1_000_000 // PACK_TOKENS


def pack_provider() -> tuple[str, str] | None:
    """(provider, payout wallet) of the single-call listing. ``AIMARKET_DYNAMIS_PACK_PROVIDER=market`` opens it to the
    whole market: any check-verified provider that serves outside buyers answers, the x402 payment goes to the hub's
    own recipient, and the hub credits the provider (and a store model's publisher) their share, cash-backed."""
    provider = os.environ.get("AIMARKET_DYNAMIS_PACK_PROVIDER", "")
    if provider == MARKET:
        wallet = x402.recipient()
        return (MARKET, wallet) if re.fullmatch(r"0x[0-9a-fA-F]{40}", wallet or "") else None
    wallet = os.environ.get("AIMARKET_DYNAMIS_PACK_WALLET", "")
    if re.fullmatch(r"p[0-9a-f]{20}", provider) and re.fullmatch(r"0x[0-9a-fA-F]{40}", wallet):
        return provider, wallet
    return None


def pack_listing(wallet: str, market: bool = False) -> Capability:
    if market:
        return Capability(
            product_id=PACK_IDS[0], capability_id=PACK_IDS[1], name="Dynamis chat on the open GPU market",
            description=("One chat answer of up to "
                         f"{PACK_TOKENS} output tokens from a DYNAMIS GPU provider that serves outside buyers and "
                         "passes the relay's spot checks. Optional model: an id from "
                         "https://dynamis.modelmarket.dev/v1/market/models (default: any loaded chat model). "
                         "Pay with x402 (USDC on Base); the provider and the model's publisher are credited their "
                         "share. The GPU operator sees your prompt."),
            input_schema={
                "type": "object", "required": ["prompt"], "additionalProperties": False,
                "properties": {"prompt": {"type": "string", "minLength": 1, "maxLength": 4000},
                               "model": {"type": "string", "minLength": 1, "maxLength": 256}},
            },
            price_per_call_usd=PACK_MICRO_USD / 1_000_000, payout_address=wallet,
            invoke_url=PACK_URL, trust_score=0.5, representative_queries=list(PACK_QUERIES),
        )
    return Capability(
        product_id=PACK_IDS[0], capability_id=PACK_IDS[1], name="Dynamis Qwen 2.5 7B chat",
        description=("Text chat on an enrolled Dynamis GPU. A purchase buys one answer "
                     f"of up to {PACK_TOKENS} output tokens. Check the listing for payment methods. "
                     "The GPU operator sees your prompt."),
        input_schema={
            "type": "object", "required": ["prompt"], "additionalProperties": False,
            "properties": {"prompt": {"type": "string", "minLength": 1, "maxLength": 4000}},
        },
        price_per_call_usd=PACK_MICRO_USD / 1_000_000, payout_address=wallet,
        invoke_url=PACK_URL, trust_score=0.5, representative_queries=list(PACK_QUERIES),
    )


def pack_balance_publisher(cap: Capability, ledger: credits.CreditsLedger) -> PackPublisher | None:
    if ((cap.product_id, cap.capability_id) != PACK_IDS or cap.invoke_url != PACK_URL
            or cap.price_per_call_usd != PACK_MICRO_USD / 1_000_000
            or not credits.enabled() or not x402.accept_enabled() or not x402.enabled()):
        return None
    asset = x402.asset_profile() or {}
    if not credits.is_base_usdc(x402.chain_id(), str(asset.get("address") or ""), int(asset.get("decimals") or 0)):
        return None
    seller = pack_provider()
    account_id = os.getenv("AIMARKET_DYNAMIS_PACK_PUBLISHER_ACCOUNT", "").strip()
    if seller is None or seller[0] == MARKET or not re.fullmatch(r"acct_[0-9a-f]+", account_id):
        return None
    provider, wallet = seller[0], seller[1].lower()
    if cap.payout_address.lower() != wallet or ledger.publisher_wallet(account_id) != wallet:
        return None
    return PackPublisher(provider, wallet, account_id)


def pack_credit_receipt(signer, publisher: PackPublisher, receipt_id: str) -> dict:
    # The prepaid rail preserves the exact seller price of the direct Base offer.
    amount = f"{Decimal(PACK_MICRO_USD) / 1_000_000:.6f}"
    receipt = {"schema": "dynamis.pack.credit/1", "receipt_id": receipt_id, "product_id": PACK_IDS[0],
               "capability_id": PACK_IDS[1], "payment_rail": "modelmarket_credits",
               "provider_id": publisher.provider_id, "publisher_account_id": publisher.account_id,
               "payout_wallet": publisher.wallet, "charged_usdc": amount, "publisher_usdc": amount,
               "cash_backed_usdc": amount}
    return {**receipt, "signature": signer.sign_object(receipt)}


async def prepare_pack(signer, cap: Capability, payload: dict) -> tuple[dict, dict]:
    seller = pack_provider()
    if (seller is None or cap.invoke_url != PACK_URL or cap.payout_address.lower() != seller[1].lower()
            or cap.price_per_call_usd != PACK_MICRO_USD / 1_000_000):
        raise HTTPException(503, "Dynamis single-call checkout is unavailable")
    prompt = payload.get("prompt")
    market = seller[0] == MARKET
    allowed = {"prompt", "model"} if market else {"prompt"}
    if (not {"prompt"} <= set(payload) <= allowed or not isinstance(prompt, str) or not prompt.strip()
            or len(prompt) > 4000):
        raise HTTPException(422, "Send one nonempty text prompt of up to 4000 characters")
    model = payload.get("model", "any") if market else "qwen2.5:7b"
    if not isinstance(model, str) or not 0 < len(model) <= 256:
        raise HTTPException(422, "model must be a model id from /v1/market/models")
    body = {"model": model, "max_tokens": PACK_TOKENS, "stream": False,
            "messages": [{"role": "user", "content": prompt}]}
    if market:
        quote = await relay(signer, "quote", {"request": body, "max_rate_micro_usd": PACK_MAX_RATE})
        wallet, rate, provider = quote.get("wallet"), quote.get("rate_micro_usd"), quote.get("provider")
        if (not isinstance(provider, str) or not re.fullmatch(r"p[0-9a-f]{20}", provider)
                or not isinstance(wallet, str) or not WALLET.fullmatch(wallet.lower())
                or quote.get("max_tokens") != PACK_TOKENS or type(rate) is not int or not 0 < rate <= PACK_MAX_RATE
                or quote.get("max_rate_micro_usd") != PACK_MAX_RATE):
            raise HTTPException(503, "No Dynamis provider serves this model within the listed price now")
        return body, quote
    quote = await relay(signer, "quote", {"request": body, "provider": seller[0]})
    wallet, rate = quote.get("wallet"), quote.get("rate_micro_usd")
    if (quote.get("provider") != seller[0] or not isinstance(wallet, str) or wallet.lower() != seller[1].lower()
            or quote.get("max_tokens") != PACK_TOKENS or type(rate) is not int
            or rate <= 0 or PACK_TOKENS * rate > PACK_MICRO_USD * 1_000_000):
        raise HTTPException(503, "The listed Dynamis provider or tariff changed")
    return body, quote


async def complete(signer, body: dict, quote: dict) -> tuple[dict, int, int]:
    result = await relay(signer, "complete", {"request": body, "quote": quote})
    usage, choices = result.get("usage"), result.get("choices")
    if not isinstance(usage, dict) or not isinstance(choices, list) or not choices:
        raise HTTPException(502, "Dynamis returned no usable completion or usage")
    prompt, output = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if type(prompt) is not int or prompt < 0 or type(output) is not int or not 0 <= output <= quote["max_tokens"]:
        raise HTTPException(502, "Dynamis returned invalid usage")
    return result, prompt, min(output, billable_tokens(choices))


def billable_tokens(choices: list) -> int:
    """An upper bound on the output tokens the returned text can hold: a provider reports its own usage, and this keeps
    a dishonest one from billing more tokens than it delivered. Tokenizers spend at most about two tokens per
    character (CJK, emoji); the margin covers stop tokens."""
    chars = 0
    for choice in choices:
        message = choice.get("message") if isinstance(choice, dict) else None
        if isinstance(message, dict):
            for key in ("content", "reasoning_content", "reasoning"):
                if isinstance(message.get(key), str):
                    chars += len(message[key])
            calls = message.get("tool_calls")
            if calls:
                chars += len(json.dumps(calls))
    return 2 * chars + 16


def credit_market_pack(ledger, quote: dict, accepted: dict | None) -> dict:
    """After a delivered open-market pack paid on chain to the hub: credit the provider's and the model publisher's
    shares of the listed price, cash-backed, once per payment. Nothing for a pinned pack (paid to the provider)."""
    if (quote.get("max_rate_micro_usd") != PACK_MAX_RATE or not isinstance(ledger, credits.CreditsLedger)
            or not isinstance(accepted, dict) or not accepted.get("ok") or not accepted.get("tx_hash")):
        return {}
    units, rate = PACK_MICRO_USD // 10, quote["rate_micro_usd"]
    receipt = "dynpack_" + str(accepted["tx_hash"]).lower()
    paid: dict[str, int] = {}
    fields: dict = {"receipt_id": receipt}
    left = units
    for role, rate_key, wallet_key in (("provider", "provider_rate_micro_usd", "wallet"),
                                        ("publisher", "publisher_rate_micro_usd", "publisher_wallet")):
        own = quote.get(rate_key)
        share = min(left, units * own // rate) if type(own) is int and 0 < own <= rate else 0
        account = provider_account(ledger, str(quote.get(wallet_key) or "")) if share else ""
        if account:
            left -= share
            paid[account] = paid.get(account, 0) + share
            fields[f"{role}_usd"], fields[f"{role}_wallet"] = credits.mc_to_usd(share), str(quote[wallet_key]).lower()
    for account, share in paid.items():
        ledger.pay_publisher(account, credits.mc_to_usd(share), receipt_id=receipt, cash_backed=True,
                             note=f"dynamis pack {quote['provider']} {quote.get('model', '')}"[:200])
    return fields


def default_max_charge_usd() -> Decimal:
    """The most one paid chat may reserve when the buyer sent no X-Max-Charge-Usd
    (AIMARKET_DYNAMIS_DEFAULT_MAX_CHARGE_USD, 0.10 by default; not a positive number means the default)."""
    try:
        value = Decimal(os.environ.get("AIMARKET_DYNAMIS_DEFAULT_MAX_CHARGE_USD", "0.10"))
    except InvalidOperation:
        return Decimal("0.10")
    return value if value.is_finite() and value > 0 else Decimal("0.10")


def charge_units(tokens: int, rate_micro_usd: int) -> int:
    # rate is micro-USDC per million output tokens. Ledger units are 10 micro-USDC.
    return (tokens * rate_micro_usd + 9_999_999) // 10_000_000


async def relay(signer, action: str, payload: dict) -> dict:
    envelope = {
        "purpose": "dynamis-billing/v1", "audience": RELAY, "action": action,
        "issued_at": int(time.time()), "nonce": secrets.token_hex(16), "body": payload,
    }
    try:
        envelope["signature"] = signer.sign_object(envelope)
        status, raw, _ = await safe_request_capped(
            "POST", f"{RELAY}/{action}", json=envelope, max_bytes=2 * 1024 * 1024,
            timeout=330 if action == "complete" else 8,
        )
        result = json.loads(raw)
    except Exception as exc:
        raise HTTPException(502, "Dynamis did not return a usable response") from exc
    if status != 200 or not isinstance(result, dict):
        raise HTTPException(status if status in {400, 404, 429, 503, 504} else 502,
                            "Dynamis could not serve the requested model")
    return verified_relay_answer(result, payload.get("quote") if action == "complete" else None)


def verified_relay_answer(result: dict, quote: dict | None) -> dict:
    """With the relay's keys pinned (AIMARKET_DYNAMIS_RELAY_PUBKEY, and _PQ_PUBKEY for the ML-DSA-65 half), refuse
    an answer whose hybrid signature does not verify, and a completion not served under the quote we sent: payouts
    are made only from wallets, rates and usage the relay signed. Unpinned, the answer is taken as before."""
    from aimarket_hub.signing import Signer

    ed, pq = os.environ.get("AIMARKET_DYNAMIS_RELAY_PUBKEY", ""), os.environ.get("AIMARKET_DYNAMIS_RELAY_PQ_PUBKEY", "")
    sig = result.get("relay_signature")
    body = {k: v for k, v in result.items() if k not in ("signature", "relay_signature")}
    if ed:
        if not Signer.verify_object_signature({**body, "signature": sig}, ed, require_pq=bool(pq),
                                              pq_public_key_b64=pq or None):
            raise HTTPException(502, "Dynamis answer signature did not verify")
        if quote is not None:
            sent = {k: v for k, v in quote.items() if k not in ("signature", "relay_signature")}
            if body.get("dynamis_quote") != sent:
                raise HTTPException(502, "Dynamis answered under a different quote")
    body.pop("dynamis_quote", None)
    return body


def provider_share_units(completion: int, quote: dict, charged: int, key: str = "provider_rate_micro_usd") -> int:
    """A seller's part of a charge, in ledger units: its rate for the delivered tokens, never more than the buyer
    paid. Zero when the relay names no such rate (a relay older than provider payouts, a model without a publisher).
    ``key`` is the provider's tariff or the model publisher's royalty."""
    rate = quote.get(key)
    if type(rate) is not int or not 0 < rate <= quote["rate_micro_usd"]:
        return 0
    return min(charged, charge_units(completion, rate))


def seller_shares(ledger: credits.CreditsLedger, quote: dict, completion: int, charged: int,
                  rid: str) -> tuple[credits.PublisherShare | None, tuple[credits.PublisherShare, ...], dict]:
    """The GPU provider's share and the model publisher's royalty for one call, as ledger shares and receipt fields.
    Together they never exceed the charge; one wallet in both roles gets one combined credit."""
    paid: dict[str, int] = {}
    fields: dict = {}
    provider = provider_share_units(completion, quote, charged)
    royalty = min(provider_share_units(completion, quote, charged, "publisher_rate_micro_usd"), charged - provider)
    for role, units, wallet_key in (("provider", provider, "wallet"), ("publisher", royalty, "publisher_wallet")):
        wallet = str(quote.get(wallet_key) or "").lower()
        account = provider_account(ledger, wallet) if units > 0 else ""
        if account:
            paid[account] = paid.get(account, 0) + units
            fields[f"{role}_usd"], fields[f"{role}_wallet"] = credits.mc_to_usd(units), wallet
    shares = [credits.PublisherShare(account, credits.mc_to_usd(units), rid,
                                     f"dynamis {quote['provider']} {quote.get('model', '')}"[:200])
              for account, units in paid.items()]
    return (shares[0] if shares else None), tuple(shares[1:]), fields


def provider_account(ledger: credits.CreditsLedger, wallet: str, *, create: bool = True) -> str:
    """The publisher account that collects one provider wallet's earnings, made on first use. Creation is serialized
    per wallet, so two first payments at once cannot open two accounts."""
    wallet = wallet.lower()
    if not WALLET.fullmatch(wallet):
        return ""
    label = PROVIDER_LABEL + wallet
    conn = ledger._conn
    def find() -> str:
        row = conn.execute(
            "SELECT account_id FROM credit_accounts WHERE label = ? AND lower(publisher_payout_wallet) = ? "
            "AND status = 'active' ORDER BY account_id LIMIT 1", (label, wallet)).fetchone()
        return str(row["account_id"]) if row else ""
    found = find()
    if found or not create:
        return found
    conn.execute("INSERT INTO job_counters (counter, n) VALUES (?, 0) ON CONFLICT DO NOTHING", (label,))
    conn.commit()
    with atomic(conn):
        conn.execute("UPDATE job_counters SET n = n + 1 WHERE counter = ?", (label,))
        found = find()
        if found:
            return found
        made = ledger._insert_account(label, 0.0, "")
        conn.execute("UPDATE credit_accounts SET publisher_payout_wallet = ? WHERE account_id = ?",
                     (wallet, made["account_id"]))
        return made["account_id"]


def provider_key_message(hub_url: str, wallet: str, issued_at: int) -> str:
    return "\n".join(("ModelMarket DYNAMIS provider account v1", f"hub: {hub_url.rstrip('/')}",
                      f"wallet: {wallet.lower()}", f"issued_at: {issued_at}",
                      "Signing replaces any earlier key of this account."))


def issue_provider_key(ledger: credits.CreditsLedger, hub_url: str, body: dict, *, now: int | None = None) -> dict:
    wallet, issued, signature = body.get("wallet"), body.get("issued_at"), body.get("signature")
    now = int(time.time()) if now is None else now
    if not isinstance(wallet, str) or not WALLET.fullmatch(wallet.lower()):
        raise HTTPException(400, "wallet must be a 0x address")
    if type(issued) is not int or abs(now - issued) > PROVIDER_KEY_TTL:
        raise HTTPException(400, f"issued_at must be a Unix time within {PROVIDER_KEY_TTL} seconds of now")
    if not isinstance(signature, str) or len(signature) not in (130, 132):
        raise HTTPException(400, "signature must be an EIP-191 personal_sign signature")
    if not deposit_watch.signature_links_available():
        raise HTTPException(503, "wallet signature verification is unavailable")
    if deposit_watch.signer_of(provider_key_message(hub_url, wallet, issued), signature) != wallet.lower():
        raise HTTPException(403, "the signature is not from this wallet")
    account = provider_account(ledger, wallet)
    used = "provider-key:" + signature.lower().removeprefix("0x")[:64]
    conn = ledger._conn
    with atomic(conn):
        if conn.execute("SELECT 1 FROM credit_ledger WHERE account_id = ? AND kind = 'key_issued' AND receipt_id = ?",
                        (account, used)).fetchone():
            raise HTTPException(409, "this signature was already used; sign a new message")
        api_key = credits._mint_key()
        conn.execute("UPDATE credit_accounts SET key_hash = ? WHERE account_id = ?", (credits.hash_key(api_key), account))
        ledger._log(account, "key_issued", 0, receipt_id=used, note="provider wallet signature")
    return {"account_id": account, "api_key": api_key, "wallet": wallet.lower(),
            "earned_usd": ledger.earnings(account),
            "next": "Withdraw with POST /ai-market/v2/account/withdrawals/quote and this key; "
                    "the payout wallet is fixed to the wallet that signed."}


def register(router, ledger, signer, *, hub_url: str, check_rate, db=None, caller_class=None) -> None:
    def tape(charged_usd: float, started: float, outcome: str, account: str = "", request: Request | None = None) -> None:
        if db is None:
            return
        try:
            # The buyer's account, as every other credit call on the tape: without it the row reads as the hub's own
            # traffic ("local" is an operator label) and an outside buyer's paid call is counted as ours.
            label = "account:" + account if account else "local"
            klass = caller_class(label, request) if caller_class is not None and request is not None else ""
            db.record_invocation(InvocationStat(
                capability_id=TAPE_IDS[0], product_id=TAPE_IDS[1], source_hub="local", price_usd=charged_usd,
                latency_ms=int((time.monotonic() - started) * 1000), success=outcome == "ok",
                timestamp=datetime.now(timezone.utc).isoformat(), outcome=outcome, consumer_hub=label,
                caller_class=klass))
        except Exception:  # noqa: BLE001 - the tape is a report; a failed write must not undo a settled charge
            pass

    @router.get(PROVIDER_KEY_PATH + "/message", include_in_schema=False)
    async def provider_key_text(wallet: str = ""):
        """The exact text a provider signs in its wallet to get its account key (valid PROVIDER_KEY_TTL seconds)."""
        if not WALLET.fullmatch(wallet.lower()):
            raise HTTPException(400, "wallet must be a 0x address")
        issued = int(time.time())
        return {"wallet": wallet.lower(), "issued_at": issued, "valid_seconds": PROVIDER_KEY_TTL,
                "message": provider_key_message(hub_url, wallet, issued)}

    @router.post(PROVIDER_KEY_PATH, include_in_schema=False)
    async def provider_key(request: Request, body: dict):
        if not credits.enabled():
            raise HTTPException(503, "ModelMarket credits are unavailable")
        client = request.client.host if request.client else "-"
        if not check_rate("dynamis-provider-key:" + client):
            raise HTTPException(429, "too many key requests")
        return issue_provider_key(ledger, hub_url, body)

    @router.get("/dynamis/stats", include_in_schema=False)
    async def dynamis_stats():
        """Market totals, public: what buyers paid on the DYNAMIS route and what providers were credited."""
        if not credits.enabled():
            raise HTTPException(503, "ModelMarket credits are unavailable")
        conn = ledger._conn
        paid = conn.execute(
            "SELECT COUNT(*) AS n, COALESCE(SUM(amount_mc), 0) AS mc FROM credit_ledger "
            "WHERE kind = 'capture' AND substr(receipt_id, 1, 4) = 'dyn_'").fetchone()
        earned = conn.execute(
            "SELECT COUNT(DISTINCT l.account_id) AS n, COALESCE(SUM(l.amount_mc), 0) AS mc FROM credit_ledger l "
            "JOIN credit_accounts a ON a.account_id = l.account_id "
            "WHERE l.kind = 'payout' AND a.label LIKE ?", (PROVIDER_LABEL + "%",)).fetchone()
        return {"paid_calls": int(paid["n"]), "buyers_paid_usd": credits.mc_to_usd(int(paid["mc"])),
                "providers_credited_usd": credits.mc_to_usd(int(earned["mc"])),
                "providers_with_earnings": int(earned["n"]),
                "note": ("Totals of the hub's credit ledger for /dynamis/chat/completions. Credited covers GPU providers "
                         "and model publishers, and is not yet withdrawn.")}

    @router.post(PATH, include_in_schema=False)
    async def paid_chat(request: Request, body: dict):
        request.state.x402_passthrough = True
        if not credits.enabled():
            raise HTTPException(503, "ModelMarket credits are unavailable")
        account = ledger.resolve(request.headers.get("x-api-key", ""))
        if not account:
            raise HTTPException(401, "a valid ModelMarket API key is required")
        refusal = mandates.bare_key_refusal(ledger._conn, account)
        if refusal is not None:
            return JSONResponse({"error": {"message": refusal.detail, "code": refusal.error}},
                                status_code=refusal.status)
        if not check_rate("dynamis:" + account):
            raise HTTPException(429, "Dynamis rate limit exceeded")

        quote = await relay(signer, "quote", {"request": body})
        limit, rate = quote.get("max_tokens"), quote.get("rate_micro_usd")
        if type(limit) is not int or not 1 <= limit <= 4096 or type(rate) is not int or not 1 <= rate <= 2_000_000_000_000:
            raise HTTPException(502, "Dynamis returned invalid billing terms")
        held = charge_units(limit, rate)
        cap = request.headers.get("x-max-charge-usd", "")
        if cap:
            try:
                cap_usd = Decimal(cap)
                if not cap_usd.is_finite() or cap_usd <= 0:
                    raise InvalidOperation
            except InvalidOperation as exc:
                raise HTTPException(400, "X-Max-Charge-Usd must be a positive dollar amount") from exc
            if Decimal(held) / credits.MILLICENTS_PER_DOLLAR > cap_usd:
                raise HTTPException(409, "maximum possible charge exceeds X-Max-Charge-Usd")
        else:
            # The tariff is the provider's own, and the buyer who sends no ceiling sees it only on the receipt:
            # without the header the call is held to a default, and a dearer one says how to allow it.
            default_cap = default_max_charge_usd()
            if Decimal(held) / credits.MILLICENTS_PER_DOLLAR > default_cap:
                return JSONResponse({"error": {
                    "code": "charge_over_default_limit",
                    "message": (f"this call could cost up to ${credits.mc_to_usd(held)}; without X-Max-Charge-Usd "
                                f"the limit is ${default_cap}. Send X-Max-Charge-Usd to allow more, or lower max_tokens."),
                }, "max_charge_usd": credits.mc_to_usd(held), "default_max_charge_usd": float(default_cap)}, status_code=409)
        rid = "dyn_" + secrets.token_hex(16)
        started = time.monotonic()
        reserve = ledger.hold(account, credits.mc_to_usd(held), rid)
        if reserve.get("error"):
            return JSONResponse({"error": {"message": reserve["error"], "code": "insufficient_credit"},
                                 "balance_usd": ledger.balance(account),
                                 "max_charge_usd": credits.mc_to_usd(held)}, status_code=402)
        captured = False
        try:
            result, prompt, completion = await complete(signer, body, quote)
            charged = charge_units(completion, rate)
            first, more, seller_fields = seller_shares(ledger, quote, completion, charged, rid)
            receipt = {
                "id": rid, "issuer": hub_url, "payment_rail": "modelmarket_credits", "unit": "USD",
                "issued_at": datetime.now(timezone.utc).isoformat(), "provider": quote["provider"], "model": quote["model"],
                "prompt_tokens": prompt, "completion_tokens": completion, "rate_usd_per_million_output": rate / 1_000_000,
                "reserved_usd": credits.mc_to_usd(held), "charged_usd": credits.mc_to_usd(charged),
            }
            receipt.update(seller_fields)
            receipt["signature"] = signer.sign_object(receipt)
            answer = JSONResponse({**result, "dynamis_billing": receipt}, headers={"X-ModelMarket-Receipt-Id": rid})
            capture = ledger.capture_hold(rid, amount_mc=charged, publisher_share=first, more_shares=more)
            if capture.get("error") or capture.get("already") or capture.get("captured_usd") != receipt["charged_usd"]:
                raise HTTPException(502, "ModelMarket could not finalize the reservation")
            captured = True
            tape(receipt["charged_usd"], started, "ok", account, request)
            answer.headers["X-ModelMarket-Balance-Usd"] = str(capture["remaining_balance"])
            return answer
        finally:
            if not captured:
                ledger.release_hold(rid)
                tape(0.0, started, "fail", account, request)
