"""Current price and tracked provider checkout for the Atli Japan pilot."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from time import monotonic
from typing import Any

import httpx

from aimarket_hub.models import Capability
from aimarket_hub.outbound_http import ResponseTooLarge, safe_request_capped

ATLI_QUOTE_IDS = ("atli-esim", "esim.atli.quote@v1")
ATLI_PLANS_URL = "https://api.heyatli.com/explore/plans"
ATLI_PLAN_ID = "59dff4c7-c8fa-4a2e-a393-54cfb5ba8063"
ATLI_CHECKOUT_URL = f"https://app.heyatli.com/explore/jp/{ATLI_PLAN_ID}?referral=MODELMARKET"
_PRICE_TTL_S = 24 * 60 * 60
_RETRY_S = 5 * 60
_MAX_CATALOGUE_BYTES = 4 * 1024 * 1024


class AtliQuoteUnavailable(RuntimeError):
    """Atli did not return a current USD price for the agreed plan."""


def quote_capability() -> Capability:
    properties = {
        "seller": {"type": "string", "const": "Atli"},
        "plan_id": {"type": "string", "const": ATLI_PLAN_ID},
        "country": {"type": "string", "const": "JP"},
        "data_gb": {"type": "integer", "const": 1},
        "validity_days": {"type": "integer", "const": 7},
        "price": {"type": "string", "description": "Current plan price as a decimal USD string."},
        "currency": {"type": "string", "const": "USD"},
        "checkout_url": {"type": "string", "format": "uri", "description": "Affiliate link to the plan at Atli."},
        "fetched_at": {"type": "string", "format": "date-time"},
        "expires_at": {"type": "string", "format": "date-time"},
    }
    return Capability(
        product_id=ATLI_QUOTE_IDS[0],
        capability_id=ATLI_QUOTE_IDS[1],
        name="Atli eSIM · Japan 1 GB / 7 days",
        description=(
            "Get the current USD price for the Atli Japan travel eSIM, 1 GB for 7 days. "
            "The quote is free and includes an affiliate link to pay at Atli."
        ),
        # Sample requests this listing answers, written by this hub as its publisher (ARD representativeQueries).
        representative_queries=[
            "Japan eSIM price for a one-week trip",
            "1 GB travel data plan for Japan with a link to buy",
            "Atli eSIM Japan 7 days quote",
        ],
        input_schema={"type": "object", "additionalProperties": False},
        output_schema={"type": "object", "properties": properties, "required": list(properties)},
        price_per_call_usd=0,
        trust_score=0.5,
    )


def _pilot_price(catalogue: Any) -> str:
    if not isinstance(catalogue, list):
        raise AtliQuoteUnavailable("Unexpected Atli catalogue format")
    japan = [row for row in catalogue if isinstance(row, dict) and row.get("id") == "jp"]
    if len(japan) != 1 or japan[0].get("countries") != ["jp"]:
        raise AtliQuoteUnavailable("The Japan-only catalogue entry is unavailable")
    packages = japan[0].get("packages")
    if not isinstance(packages, list):
        raise AtliQuoteUnavailable("Atli did not return Japan packages")
    matches = [row for row in packages if isinstance(row, dict) and row.get("id") == ATLI_PLAN_ID]
    if len(matches) != 1:
        raise AtliQuoteUnavailable("The agreed Atli package is unavailable")
    plan = matches[0]
    if (type(plan.get("data_amount_gb")) is not int or plan["data_amount_gb"] != 1
            or plan.get("validity_days") != 7 or plan.get("is_unlimited", False)):
        raise AtliQuoteUnavailable("The agreed Atli package is unavailable or has changed")
    value = plan.get("price_usd")
    if type(value) not in (Decimal, int):
        raise AtliQuoteUnavailable("The Atli package has no numeric USD price")
    price = Decimal(value)
    if not price.is_finite() or not 0 < price < 10000 or price != price.quantize(Decimal("0.01")):
        raise AtliQuoteUnavailable("The Atli package has an invalid USD price")
    return format(price, ".2f")


async def fetch_atli_quote() -> dict[str, Any]:
    try:
        status, body, headers = await safe_request_capped(
            "GET", ATLI_PLANS_URL, headers={"Accept": "application/json", "User-Agent": "ModelMarket/1.0"},
            timeout=10, max_bytes=_MAX_CATALOGUE_BYTES,
        )
        if status != 200 or headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
            raise AtliQuoteUnavailable("The Atli catalogue is unavailable")
        price = _pilot_price(json.loads(body, parse_float=Decimal))
    except (httpx.HTTPError, OSError, ValueError, ArithmeticError, RecursionError, ResponseTooLarge) as exc:
        raise AtliQuoteUnavailable("The Atli catalogue is unavailable") from exc
    now = datetime.now(UTC)
    return {
        "seller": "Atli",
        "plan_id": ATLI_PLAN_ID,
        "country": "JP",
        "data_gb": 1,
        "validity_days": 7,
        "price": price,
        "currency": "USD",
        "checkout_url": ATLI_CHECKOUT_URL,
        "fetched_at": now.isoformat(),
        "expires_at": (now + timedelta(seconds=_PRICE_TTL_S)).isoformat(),
    }


class AtliQuoteCache:
    """Refresh only when needed and never serve a price older than one day."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._quote: dict[str, Any] | None = None
        self._refresh_at = 0.0

    async def get(self) -> dict[str, Any]:
        async with self._lock:
            if monotonic() >= self._refresh_at:
                try:
                    self._quote = await fetch_atli_quote()
                except AtliQuoteUnavailable:
                    self._quote = None
                    self._refresh_at = monotonic() + _RETRY_S
                    raise
                self._refresh_at = monotonic() + _PRICE_TTL_S
            if self._quote is None:
                raise AtliQuoteUnavailable("The Atli catalogue is unavailable")
            return self._quote.copy()
