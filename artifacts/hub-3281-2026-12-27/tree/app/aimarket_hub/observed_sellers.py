"""Observed sellers: x402 sellers listed from what they already publish, with their consent.

A seller joins the federation by publishing a signed manifest and keeping it current. Two
x402 sellers we asked on 2026-10-30 (TensorFeed, SWARM) declined for the same reason: the
manifest, keeping its prices in step with the live ones and signing receipts is work, and it
pays only once buyers come back. Nobody's buyers come back yet, so the door cost more than
anything behind it.

This tier moves that work to the hub. With the seller's consent (one email, recorded by the
operator) the hub reads the seller's own x402 discovery document (``/.well-known/x402``),
sends each listed route one UNPAID request and reads the ``402``: price, asset, network and
``payTo``. A hub may opt in to observing exact GET URLs authorized by a seller whose
discovery paths are absent. Only what the live ``402`` said is listed, and only as an observation:

- nothing here is signed by the seller, and the hub does not claim it was;
- the hub never sits in the payment path: a buyer calls the seller's URL itself and pays per
  the ``402`` it receives;
- the first ``payTo`` seen (or the one the seller gave with consent) is pinned, and a route
  whose ``402`` names another recipient is withdrawn until the operator re-confirms. A
  changed recipient is what a hijacked seller looks like;
- observed routes live in their own table, never in the catalogue: they are not in
  ``/manifest``, ``/search`` ``matches``, ``/invoke`` or ``peers`` (spec §2.7).
"""

from __future__ import annotations

import calendar
import json
import logging
import math
import os
import re
import time
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import quote, urlparse

from aimarket_hub import crawler as _crawler

logger = logging.getLogger(__name__)

TIER = "observed"
EXPLICIT_GET_SOURCE = "operator_explicit_get"

#: The x402 discovery convention: `/.well-known/x402`, served by some as `x402.json`.
DISCOVERY_PATHS = ("/.well-known/x402", "/.well-known/x402.json")

#: TensorFeed's discovery document is about 0.9 MB (170 routes with full schemas).
MAX_DISCOVERY_BYTES = 2_097_152
#: A 402 is an offer, not a payload.
MAX_PROBE_BYTES = 65_536

PROBE_TIMEOUT_S = 10.0

#: The only fields a consent record may carry; anything else in the request is dropped.
CONSENT_FIELDS = ("by", "at", "how", "note")

#: The key, inside a seller's consent, of its separate agreement that an outside record (the date
#: of an outside buyer's last paid test, its counts) stands next to its routes in a filtered search.
#: Being listed is not that agreement: a seller asked on 2026-12-26 declined it while staying listed.
DELIVERY_RECORD_CONSENT = "delivery_record"


def _env_int(name: str, default: int, minimum: int) -> int:
    try:
        return max(minimum, int(os.getenv(name, str(default)) or default))
    except ValueError:
        return default


def enabled() -> bool:
    """On unless switched off — with no consented seller it does nothing.

    Off in the UNI realm: an observed seller is paid on a real chain, and the bubble must
    never hand a participant a real payment offer (see ``x402.asset_profile``).
    """
    if os.getenv("AIMARKET_OBSERVED_SELLERS", "1").strip().lower() in ("0", "false", "no"):
        return False
    from aimarket_hub import realm

    return not realm.is_uni()


def interval_s() -> int:
    """How often each seller is observed. At least an hour: every probe is a request the
    seller answers for free."""
    return _env_int("AIMARKET_OBSERVED_INTERVAL_S", 21_600, 3_600)


def max_routes() -> int:
    """Routes probed per seller. A consent that names routes is honoured within this cap."""
    return min(100, _env_int("AIMARKET_OBSERVED_MAX_ROUTES", 25, 1))


def ttl_s() -> int:
    """A route not re-observed within two cycles is no longer served."""
    return 2 * interval_s()


# ── Seller identity ──────────────────────────────────────────────────


def normalize_origin(url: str) -> str:
    """``https://host[:port]`` for an https URL, else ``""``. Paths are not identities."""
    if not isinstance(url, str) or any(ord(c) <= 32 or ord(c) == 127 for c in url):
        return ""
    try:
        parsed = urlparse(url)
        parsed.port  # Invalid ports and malformed bracketed hosts must fail closed.
    except ValueError:
        return ""
    if parsed.scheme != "https" or not parsed.hostname:
        return ""
    if parsed.username or parsed.password:
        return ""
    return f"https://{parsed.netloc.lower()}"


def same_origin(url: str, origin: str) -> bool:
    """A route counts only on the seller's own origin (spec §3.1, the `endpoint` rule)."""
    return bool(origin) and normalize_origin(url) == origin and urlparse(url).scheme == "https"


def _explicit_get_routes(seller: dict[str, Any]) -> list[dict[str, Any]]:
    """Operator-approved GET probes for consented sellers without a discovery document."""
    origin = seller["origin"]
    configured = {value.strip().rstrip("/").lower() for value in
                  os.getenv("AIMARKET_OBSERVED_EXPLICIT_GET_ORIGINS", "").split(",")}
    consent = seller.get("consent") or {}
    pin = str(seller.get("pinned_pay_to") or "")
    confirmed = str(consent.get("confirmed_pay_to") or "")
    if (origin not in configured or not enabled() or not re.fullmatch(r"0x[0-9a-fA-F]{40}", pin)
            or pin == "0x" + "0" * 40
            or pin.lower() != confirmed.lower() or not (consent.get("by") and consent.get("at"))):
        return []
    urls = dict.fromkeys(u for u in seller.get("allowed_routes") or []
                         if isinstance(u, str) and len(u) <= 500 and same_origin(u, origin)
                         and not urlparse(u).fragment)
    return [{"url": url, "method": "GET", "listed_price_usd": None, "source": EXPLICIT_GET_SOURCE}
            for url in list(urls)[:max_routes()]]


def clean_consent(raw: Any) -> dict[str, str]:
    """The consent record as stored: who agreed, when, how. ``by`` and ``at`` are required."""
    if not isinstance(raw, dict):
        raise ValueError("consent must be an object with at least `by` and `at`")
    out = {k: str(raw.get(k) or "").strip()[:200] for k in CONSENT_FIELDS if raw.get(k)}
    if not out.get("by") or not out.get("at"):
        raise ValueError("consent needs `by` (who agreed) and `at` (when)")
    return out


def public_consent(consent: dict[str, Any]) -> dict[str, Any]:
    """What the public listing says about consent: that it exists, when and how.

    ``by`` is usually a person's email address; it stays with the operator."""
    record = consent.get(DELIVERY_RECORD_CONSENT) if isinstance(consent.get(DELIVERY_RECORD_CONSENT), dict) else {}
    return {
        "recorded": bool(consent.get("by") and consent.get("at")),
        "at": consent.get("at") or "",
        "how": consent.get("how") or "",
        # Whether the seller agreed that an outside record stands next to its routes in a
        # filtered search (``delivery_record_agreed``). Only that it did and when.
        DELIVERY_RECORD_CONSENT: {
            "recorded": bool(record.get("by") and record.get("at")),
            "at": record.get("at") or "",
        },
    }


# ── The seller's discovery document ─────────────────────────────────


def _price_from_endpoint(entry: dict[str, Any]) -> float | None:
    for key, scale in (("priceUsd", 1.0), ("price_usd", 1.0), ("priceUsdCents", 0.01)):
        value = entry.get(key)
        if value is None:
            continue
        if isinstance(value, bool):
            return None
        try:
            price = float(value) * scale
            return price if math.isfinite(price) and price >= 0 else None
        except (TypeError, ValueError, OverflowError):
            return None
    return None


def _price_from_accepts(accepts: Any) -> float | None:
    """USD from a USDC offer's atomic amount; ``None`` for any other asset."""
    if not isinstance(accepts, list):
        return None
    for accept in accepts:
        if not isinstance(accept, dict):
            continue
        offer = offer_terms(accept)
        if offer and offer.get("price_usd") is not None:
            return offer["price_usd"]
    return None


def _first_description(*values: Any) -> str:
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()[:1000]
    return ""


def parse_discovery(doc: Any, origin: str) -> list[dict[str, Any]]:
    """Routes a discovery document lists on the seller's own origin, in document order.

    Six shapes are read, all seen on live sellers (the first five on 2026-10-30):

    - ``endpoints[]`` with ``url`` / ``method`` / ``description`` / ``priceUsdCents`` (SWARM);
    - ``items[]``, Bazaar style, with ``resource`` as a string or ``{url, description}`` and
      ``accepts[]`` (textokit, TensorFeed);
    - a top-level ``accepts[]`` whose entries name their ``resource`` (agent-exec);
    - ``resources[]`` as objects with ``url`` / ``method`` / ``description`` (our own gateway);
    - ``resources[]`` holding Bazaar-style items, ``resource`` instead of ``url`` (PriorSeal,
      2026-11-10);
    - ``resources[]``, bare URLs: the minimum the convention asks for.

    A listed price is what the document says; the hub lists what the ``402`` says.
    """
    if not isinstance(doc, dict):
        return []
    routes: dict[str, dict[str, Any]] = {}

    def add(url: Any, method: Any = "", description: str = "", price: float | None = None) -> None:
        if not isinstance(url, str) or not same_origin(url, origin):
            return
        url = url.strip()
        route = routes.setdefault(url, {
            "url": url, "method": "", "description": "", "listed_price_usd": None,
        })
        verb = str(method or "").strip().upper()
        if verb in ("GET", "POST") and not route["method"]:
            route["method"] = verb
        if description and not route["description"]:
            route["description"] = description
        if price is not None and route["listed_price_usd"] is None:
            route["listed_price_usd"] = price

    for entry in doc.get("endpoints") or []:
        if isinstance(entry, dict):
            add(entry.get("url"), entry.get("method"),
                _first_description(entry.get("description")), _price_from_endpoint(entry))
    def add_item(item: dict[str, Any]) -> None:
        resource = item.get("resource")
        url = resource.get("url") if isinstance(resource, dict) else resource
        desc = _first_description(
            resource.get("description") if isinstance(resource, dict) else "",
            item.get("description"),
            *[a.get("description") for a in (item.get("accepts") or []) if isinstance(a, dict)],
        )
        add(url, item.get("method"), desc, _price_from_accepts(item.get("accepts")))

    for item in doc.get("items") or []:
        if isinstance(item, dict):
            add_item(item)
    for accept in doc.get("accepts") or []:
        if isinstance(accept, dict):
            add(accept.get("resource"), accept.get("method"),
                _first_description(accept.get("description")), _price_from_accepts([accept]))
    for entry in doc.get("resources") or []:
        if isinstance(entry, dict) and entry.get("url") is None and entry.get("resource") is not None:
            add_item(entry)
        elif isinstance(entry, dict):
            add(entry.get("url"), entry.get("method"),
                _first_description(entry.get("description")), _price_from_endpoint(entry))
        else:
            add(entry)
    for route in routes.values():
        route["method"] = route["method"] or "POST"
    return list(routes.values())


def select_routes(routes: list[dict[str, Any]], allowed: list[str] | None,
                  limit: int) -> list[dict[str, Any]]:
    """The routes to probe: the ones the seller consented to, else all, at most ``limit``."""
    if allowed:
        wanted = [u.strip() for u in allowed if isinstance(u, str) and u.strip()]
        by_url = {r["url"]: r for r in routes}
        return [by_url[u] for u in wanted if u in by_url][:limit]
    return routes[:limit]


def seller_name(doc: Any, origin: str) -> str:
    if isinstance(doc, dict):
        publisher = doc.get("publisher") if isinstance(doc.get("publisher"), dict) else {}
        name = _first_description(doc.get("name"), publisher.get("name"))
        if name:
            return name[:120]
    return urlparse(origin).hostname or origin


# ── The 402 ──────────────────────────────────────────────────────────


def _usdc_decimals(network: str, asset: str) -> int | None:
    """Decimals of a USDC contract this hub knows, else ``None`` (no USD price is invented)."""
    from aimarket_hub.x402 import ASSET_PROFILES, CAIP2_BY_CHAIN

    caip = CAIP2_BY_CHAIN.get(network, network)
    for (chain, symbol), profile in ASSET_PROFILES.items():
        if symbol != "USDC":
            continue
        if CAIP2_BY_CHAIN.get(chain) == caip and str(profile.get("address", "")).lower() == asset.lower():
            return int(profile.get("decimals", 6))
    return None


def offer_terms(accept: dict[str, Any]) -> dict[str, Any] | None:
    """One x402 ``accepts`` entry as listing terms, or ``None`` if it names no recipient."""
    from aimarket_hub.x402 import CAIP2_BY_CHAIN

    pay_to = str(accept.get("payTo") or "").strip()
    if not pay_to:
        return None
    network = str(accept.get("network") or "").strip()
    asset = str(accept.get("asset") or "").strip()
    raw = accept.get("maxAmountRequired", accept.get("amount"))
    # Exact USDC offers use positive uint256 atomic amounts. Python's int()
    # also accepts signs, underscores and Unicode digits, and unbounded values
    # can overflow the price conversion or bypass a buyer's positive budget.
    if isinstance(raw, bool) or not isinstance(raw, (str, int)):
        return None
    text = str(raw)
    if re.fullmatch(r"[0-9]{1,78}", text) is None:
        return None
    atomic = int(text)
    if not 0 < atomic < 2 ** 256:
        return None
    decimals = _usdc_decimals(network, asset) if asset else None
    price = atomic / (10 ** decimals) if atomic is not None and decimals is not None else None
    return {
        "scheme": str(accept.get("scheme") or ""),
        "network": CAIP2_BY_CHAIN.get(network, network),
        "asset": asset,
        "amount_atomic": str(atomic) if atomic is not None else "",
        "price_usd": price,
        "pay_to": pay_to,
    }


#: A purchase with test money says nothing about a route sold for real money.
_TEST_NETWORKS = frozenset({"eip155:84532", "eip155:11155111"})


def _other_networks(accepts: list[Any], first: dict[str, Any]) -> list[str]:
    """The other networks on which the same ``402`` takes USDC for the same recipient.

    The listing shows the first offer. An outside buyer may have paid the same route on another
    one (PriorSeal, 2026-12-26: Ethereum first, Base second), and that is still this route.
    """
    out: list[str] = []
    for accept in accepts:
        terms = offer_terms(accept) if isinstance(accept, dict) else None
        if (
            terms
            and terms["price_usd"] is not None
            and terms["pay_to"].lower() == first["pay_to"].lower()
            and terms["network"] not in {first["network"], *_TEST_NETWORKS, *out}
        ):
            out.append(terms["network"])
    return out


def offer_from_402(payload: Any, headers: dict[str, Any] | None) -> dict[str, Any] | None:
    """The first usable offer of a ``402``: V1 ``accepts`` in the body, else V2 in the
    ``PAYMENT-REQUIRED`` header (the same two places the admission assay reads)."""
    from aimarket_hub.federation_assay import x402_header_offer

    body = payload if isinstance(payload, dict) else {}
    accepts = body.get("accepts")
    version = body.get("x402Version")
    header = None
    if not (isinstance(accepts, list) and accepts):
        header = x402_header_offer(headers)
        accepts = header.get("accepts") if header else None
        version = header.get("x402Version") if header else version
    if not isinstance(accepts, list):
        return None
    for accept in accepts:
        if isinstance(accept, dict):
            terms = offer_terms(accept)
            if terms:
                resource = (header or body).get("resource")
                terms["x402_version"] = version if isinstance(version, int) else None
                terms["offer_description"] = _first_description(
                    resource.get("description") if isinstance(resource, dict) else "",
                    accept.get("description"),
                )
                others = _other_networks(accepts, terms)
                if others:
                    terms["other_networks"] = others
                return terms
    return None


async def _default_request(method: str, url: str, headers: dict[str, str], max_bytes: int,
                           json_body: dict | None) -> dict[str, Any]:
    from aimarket_hub.outbound_http import ResponseTooLarge, safe_request_capped

    try:
        status, raw, reply_headers = await safe_request_capped(
            method, url, json=json_body, headers=headers, timeout=PROBE_TIMEOUT_S,
            max_bytes=max_bytes,
        )
    except ResponseTooLarge as exc:
        return {"status": 0, "error": str(exc)}
    except Exception as exc:  # noqa: BLE001 - a seller being down is an observation
        return {"status": 0, "error": f"{type(exc).__name__}: {str(exc)[:200]}"}
    parsed = None
    if raw:
        try:
            parsed = json.loads(raw)
        except ValueError:
            parsed = None
    return {"status": status, "json": parsed, "headers": reply_headers}


def _request_headers(hub_url: str) -> dict[str, str]:
    headers = {"User-Agent": _crawler.USER_AGENT, "Accept": "application/json"}
    if hub_url:
        headers["X-AIMarket-Observer"] = hub_url
    return headers


async def fetch_discovery(origin: str, *, hub_url: str = "", request: Any = None
                          ) -> tuple[str, Any, str, bool]:
    """The first JSON document, or whether both discovery paths report it absent."""
    request = request or _default_request
    last_error = "no discovery document"
    absent = True
    for path in DISCOVERY_PATHS:
        url = origin + path
        reply = await request("GET", url, _request_headers(hub_url), MAX_DISCOVERY_BYTES, None)
        if reply.get("status") == 200 and isinstance(reply.get("json"), dict):
            return url, reply["json"], "", False
        absent = absent and reply.get("status") in (404, 410)
        last_error = reply.get("error") or f"{url} answered {reply.get('status')}"
    return "", None, last_error, absent


# HEAD-first: what a seller can do so that a listing check costs it nothing. A seller that
# answers HEAD with its 402 (the terms in the V2 PAYMENT-REQUIRED header, since HEAD carries
# no body) before its free-tier check is quoted without serving a call or counting one
# against a trial. Most frameworks do not do this by default — Express and Starlette run the
# GET handler for HEAD, and a POST-only route answers 404/405 — so HEAD is tried first and the
# unpaid request of §2.7 is the fallback. A 2xx to HEAD means the seller served the route for
# free (the free call is already spent), so there is no fallback on discovered routes.
# Explicit GET routes have separate operator and seller authorization for one GET probe.
_HEAD_FALLBACK_STATUSES = frozenset({0, 400, 404, 405, 422, 501})


async def probe_route(route: dict[str, Any], *, hub_url: str = "", request: Any = None,
                      expected_pay_to: str = "") -> dict[str, Any]:
    """At most two unpaid requests to a route, HEAD first. Never carries a payment header."""
    request = request or _default_request
    method = route.get("method") or "POST"
    explicit = route.get("source") == EXPLICIT_GET_SOURCE

    def read_offer(reply: dict[str, Any]) -> dict[str, Any] | None:
        if not explicit:
            return offer_from_402(reply.get("json"), reply.get("headers"))
        from aimarket_hub.x402_bridge import BridgeRefused, choose_offer

        try:
            offer = choose_offer(
                reply.get("json"), reply.get("headers"), limit_usd=math.inf,
                expected_pay_to=expected_pay_to, explicit_get_url=route["url"],
            )
        except BridgeRefused:
            return None
        resource = offer.resource if isinstance(offer.resource, dict) else {}
        return {
            **(offer_terms(offer.accept) or {}),
            "x402_version": offer.x402_version,
            "offer_description": _first_description(resource.get("description"), offer.accept.get("description")),
        }

    head = await request("HEAD", route["url"], _request_headers(hub_url), MAX_PROBE_BYTES, None)
    head_status = int(head.get("status") or 0)
    head_offer = read_offer(head) if head_status == 402 else None
    if head_offer is not None:
        reply, probe_method = head, "HEAD"
    elif head_status in _HEAD_FALLBACK_STATUSES or head_status == 402 or (
        200 <= head_status < 300 and method == "GET" and explicit
    ):
        # No terms on HEAD (a 402 with its offer only in a body HEAD cannot carry, or a route
        # that does not answer HEAD): the one unpaid request of §2.7.
        reply = await request(
            method, route["url"], {**_request_headers(hub_url), "Content-Type": "application/json"}
            if method == "POST" else _request_headers(hub_url),
            MAX_PROBE_BYTES, {} if method == "POST" else None,
        )
        probe_method = method
    else:
        reply, probe_method = head, "HEAD"
    status = int(reply.get("status") or 0)
    # Milliseconds: a seller matching our probes to its own logs needs more than whole seconds
    # (2026-11-25: a 14:32:02.126 request read as outside a window written as "to 14:32:02").
    seen = {"http_status": status, "probed_at": _now_iso_ms(), "probe_method": probe_method}
    if status == 402:
        offer = head_offer if probe_method == "HEAD" else read_offer(reply)
        if offer is None:
            detail = "402 has no matching Base USDC offer for this route and pinned recipient" if explicit else "402 named no recipient"
            return {**seen, "result": "no_offer", "detail": detail}
        if offer.get("price_usd") is None:
            return {**seen, **offer, "result": "unknown_asset",
                    "detail": "the 402 asks for an asset this hub cannot price in USD"}
        return {**seen, **offer, "result": "quoted"}
    if status in (400, 422):
        return {**seen, "result": "input_required",
                "detail": "answered before quoting: the route validates its input first"}
    if 200 <= status < 300:
        return {**seen, "result": "not_priced", "detail": "answered without asking for payment"}
    return {**seen, "result": "unreachable",
            "detail": reply.get("error") or f"answered {status}"}


def _now_iso(now: float | None = None) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now if now is not None else time.time()))


def _now_iso_ms(now: float | None = None) -> str:
    stamp = now if now is not None else time.time()
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(stamp)) + f".{int(stamp * 1000) % 1000:03d}Z"


def judge_route(route: dict[str, Any], probe: dict[str, Any], pinned_pay_to: str) -> dict[str, Any]:
    """The stored observation of one route: what was listed, what the 402 said, and whether
    it is served."""
    row = {
        "url": route["url"],
        "method": route.get("method") or "POST",
        "description": route.get("description") or probe.get("offer_description") or "",
        "listed_price_usd": route.get("listed_price_usd"),
        **{k: v for k, v in probe.items() if k != "offer_description"},
    }
    if route.get("source") == EXPLICIT_GET_SOURCE:
        row["source"] = EXPLICIT_GET_SOURCE
    if probe.get("result") != "quoted":
        row["listed"] = False
        return row
    if pinned_pay_to and probe.get("pay_to", "").lower() != pinned_pay_to.lower():
        row.update(listed=False, result="pay_to_changed",
                   detail="the 402 names a different payTo than the pinned one; the operator "
                          "must re-confirm with the seller")
        return row
    listed_price = route.get("listed_price_usd")
    if listed_price is not None:
        row["price_matches_listing"] = abs(float(listed_price) - float(probe["price_usd"])) < 1e-9
    row["listed"] = True
    return row


async def observe_seller(seller: dict[str, Any], *, hub_url: str = "", request: Any = None,
                         now: float | None = None) -> dict[str, Any]:
    """Observe one consented seller. Returns the fields to store; writes nothing."""
    origin = seller["origin"]
    discovery_url, doc, error, absent = await fetch_discovery(origin, hub_url=hub_url, request=request)
    observed_at = _now_iso(now)
    if doc is None:
        candidates = _explicit_get_routes(seller) if absent else []
    else:
        candidates = select_routes(parse_discovery(doc, origin), seller.get("allowed_routes"), max_routes())
    if doc is None and not candidates:
        return {"observed_at": observed_at, "last_error": error, "discovery_url": "",
                "routes": [], "name": seller.get("name") or origin,
                "pinned_pay_to": seller.get("pinned_pay_to") or ""}
    pinned = seller.get("pinned_pay_to") or ""
    routes = []
    served_free = False
    for route in candidates:
        probe = await probe_route(route, hub_url=hub_url, request=request, expected_pay_to=pinned)
        if not pinned and probe.get("result") == "quoted":
            # Pinned on first sight, like a peer's key: what changes later is the signal.
            pinned = probe.get("pay_to") or ""
        routes.append(judge_route(route, probe, pinned))
        if probe.get("result") == "not_priced":
            # The seller did the work for free: a free tier (TensorFeed gives each IP 100
            # calls a day). Every further probe would spend that allowance on a listing
            # check, so the cycle stops here.
            served_free = True
            break
    probed = {r["url"] for r in routes}
    missing = [u for u in (seller.get("allowed_routes") or [])
               if u not in {c["url"] for c in candidates}]
    if missing:
        source = "discovery document" if doc is not None else "eligible fixed GET routes"
        error = f"not in the {source}: {', '.join(missing[:5])}"
    else:
        error = ""
    if served_free:
        skipped = sum(1 for c in candidates if c["url"] not in probed)
        error = ("a route answered without asking for payment; the rest of this cycle "
                 f"({skipped} route(s)) was skipped so as not to use the seller's free calls")
    if not candidates:
        error = "the discovery document lists no route on the seller's own origin"
    return {
        "observed_at": observed_at,
        "last_error": error,
        "discovery_url": discovery_url,
        "routes": routes,
        "name": seller.get("name") or seller_name(doc, origin),
        "pinned_pay_to": pinned,
    }


# ── What is served ───────────────────────────────────────────────────


def _parse_iso(value: str) -> float | None:
    try:
        whole, _, fraction = value.partition(".")
        if fraction:
            if not (fraction.endswith("Z") and fraction[:-1].isdigit()):
                return None
            return float(calendar.timegm(time.strptime(whole + "Z", "%Y-%m-%dT%H:%M:%SZ"))) + float("0." + fraction[:-1])
        return float(calendar.timegm(time.strptime(value, "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError, AttributeError):
        return None


def is_fresh(observed_at: str, now: float | None = None) -> bool:
    stamp = _parse_iso(observed_at)
    return stamp is not None and (now if now is not None else time.time()) - stamp <= ttl_s()


def is_due(seller: dict[str, Any], now: float | None = None) -> bool:
    stamp = _parse_iso(seller.get("observed_at") or "")
    return stamp is None or (now if now is not None else time.time()) - stamp >= interval_s()


HOW_TO_BUY = (
    "Call the url yourself and pay per the 402 it returns. This hub is not in the payment "
    "path and holds no seller signature: refuse if that 402 names another payTo than pay_to "
    "here, or asks for more than amount_atomic."
)


# ── Outside records (spec §2.7) ──────────────────────────────────────

#: Services that pay x402 sellers themselves and publish what each paid call returned. A
#: listing links each seller and each route to them, so a buyer can read what an independent
#: buyer received before it pays: an observation says only what the unpaid 402 asked for.
#: The hub builds the links and nothing more: it does not fetch them, run them or vouch for
#: their answers. vet402 confirmed on 2026-11-14 that ``/sellers/<host>`` is the URL it keeps
#: stable and that ``/api/v1/check`` needs no key.
OUTSIDE_RECORDERS: dict[str, dict[str, str]] = {
    "vet402": {
        "record": "https://vet402.com/sellers/{host}",
        "check": "https://vet402.com/api/v1/check?url={url}&method={method}",
    },
}

OUTSIDE_RECORDS_NOTE_OFF = (
    "outside_records and outside_checks link to services that pay these sellers themselves and "
    "publish what each paid call returned. This hub builds the links only: it does not run or "
    "read those services, and their answers are not part of what this listing vouches for."
)

OUTSIDE_RECORDS_NOTE_ON = (
    "outside_records and outside_checks link to services that pay these sellers themselves and "
    "publish what each paid call returned. When AIMARKET_OBSERVED_DELIVERY_FLOOR is on, this hub "
    "reads those check URLs on a timer for search filtering only; it still does not vouch for "
    "their answers."
)

#: Vet402 check JSON can be large; cap it like an observed 402 probe.
MAX_DELIVERY_RECORD_BYTES = MAX_PROBE_BYTES

DELIVERY_FLOOR_STATES = ("meets_floor", "below_floor", "no_paid_test", "record_not_read")

#: A route left out of a filtered search because its seller has not agreed to the record. Such a
#: route is not shown with the record and not shown without it: being in a result filtered on
#: an outside record already says something about it.
SELLER_NOT_AGREED = "seller_not_agreed"
DELIVERY_FLOOR_EXCLUDED = (*DELIVERY_FLOOR_STATES, SELLER_NOT_AGREED)


def delivery_record_agreed(seller: dict[str, Any]) -> bool:
    """Whether this seller agreed to outside records next to its routes (who and when, both)."""
    consent = seller.get("consent") if isinstance(seller.get("consent"), dict) else {}
    record = consent.get(DELIVERY_RECORD_CONSENT)
    return isinstance(record, dict) and bool(record.get("by") and record.get("at"))


def delivery_record_origins(db: Any) -> set[str]:
    """Origins of the sellers that agreed. A failed read is nobody: the floor fails closed."""
    try:
        return {s["origin"] for s in db.list_observed_sellers() if delivery_record_agreed(s)}
    except Exception:  # noqa: BLE001 - a read error must not show a record nobody agreed to
        logger.warning("observed delivery records: could not read seller agreements")
        return set()


def delivery_floor_enabled() -> bool:
    """Off by default (``AIMARKET_OBSERVED_DELIVERY_FLOOR=0``). Any other value turns reads on."""
    return _env_int("AIMARKET_OBSERVED_DELIVERY_FLOOR", 0, 0) != 0


def delivery_record_interval_s() -> int:
    """At most one vet402 read per route per interval (default six hours)."""
    return _env_int("AIMARKET_OBSERVED_DELIVERY_RECORD_INTERVAL_S", 21_600, 3_600)


def delivery_record_ttl_s() -> int:
    """A cached record older than two intervals is not used for floor decisions."""
    return 2 * delivery_record_interval_s()


def outside_records_note() -> str:
    return OUTSIDE_RECORDS_NOTE_ON if delivery_floor_enabled() else OUTSIDE_RECORDS_NOTE_OFF


# Historical name used in federation listing responses.
OUTSIDE_RECORDS_NOTE = OUTSIDE_RECORDS_NOTE_OFF


def outside_recorders() -> list[str]:
    """The outside records this hub links: ``AIMARKET_OBSERVED_OUTSIDE_RECORDS``, a comma list
    of names from ``OUTSIDE_RECORDERS`` (default ``vet402``). ``none`` or an empty value links
    nothing; an unknown name is ignored."""
    raw = os.getenv("AIMARKET_OBSERVED_OUTSIDE_RECORDS", "vet402")
    names = [n.strip().lower() for n in raw.split(",") if n.strip()]
    return [n for n in dict.fromkeys(names) if n in OUTSIDE_RECORDERS]


def _record_host(origin: str) -> str:
    """The host exactly as the seller's origin has it. Records are kept per host:
    ``www.oracleinsight.xyz`` has a vet402 page and ``oracleinsight.xyz`` has none, so the
    host is never shortened. An origin with an explicit port gets no link."""
    norm = normalize_origin(origin)
    if not norm:
        return ""
    parsed = urlparse(norm)
    if parsed.port is not None:
        return ""
    return parsed.hostname or ""


def outside_records(origin: str) -> list[dict[str, str]]:
    """Links to what independent buyers published about this seller."""
    host = _record_host(origin)
    if not host:
        return []
    return [{"by": name, "url": OUTSIDE_RECORDERS[name]["record"].format(host=host)}
            for name in outside_recorders()]


def _outside_check_url(url: str, verb: str, network: str = "") -> str:
    check = OUTSIDE_RECORDERS["vet402"]["check"].format(url=quote(url, safe=""), method=verb)
    if network:
        check += "&network=" + quote(network, safe="")
    return check


def outside_checks(url: str, method: str, network: str = "") -> list[dict[str, str]]:
    """Links an agent can GET before it pays this route: the outside service's answer for
    exactly this URL and method."""
    if not isinstance(url, str) or not normalize_origin(url) or not same_origin(url, normalize_origin(url)):
        return []
    verb = str(method or "POST").upper()
    if not re.fullmatch(r"[A-Z]{3,7}", verb):
        verb = "POST"
    return [{"by": name, "url": _outside_check_url(url, verb, network if name == "vet402" else "")}
            for name in outside_recorders()]


def served_routes(sellers: list[dict[str, Any]], *, hub_url: str = "",
                  now: float | None = None) -> list[dict[str, Any]]:
    """Every route a buyer may be shown: listed on its last observation, and that observation
    is fresh."""
    out = []
    for seller in sellers:
        if not is_fresh(seller.get("observed_at") or "", now):
            continue
        allowed_explicit = {r["url"] for r in _explicit_get_routes(seller)}
        for route in seller.get("routes") or []:
            if not route.get("listed"):
                continue
            explicit = route.get("source") == EXPLICIT_GET_SOURCE
            if explicit and (route.get("method") != "GET"
                             or str(route.get("pay_to") or "").lower() != str(seller.get("pinned_pay_to") or "").lower()
                             or route["url"] not in allowed_explicit):
                continue
            out.append({
                "tier": TIER,
                "url": route["url"],
                "method": route.get("method") or "POST",
                "seller": seller["origin"],
                "seller_name": seller.get("name") or seller["origin"],
                "description": route.get("description") or "",
                "price_usd": route.get("price_usd"),
                "amount_atomic": route.get("amount_atomic") or "",
                "asset": route.get("asset") or "",
                "network": route.get("network") or "",
                **({"other_networks": route["other_networks"]} if route.get("other_networks") else {}),
                "pay_to": route.get("pay_to") or "",
                "x402_version": route.get("x402_version"),
                "observed_at": route.get("probed_at") or seller.get("observed_at") or "",
                "observed_by": hub_url,
                "signed_by_seller": False,
                "how_to_buy": HOW_TO_BUY,
                "outside_checks": outside_checks(route["url"], route.get("method") or "POST"),
                **({"source": EXPLICIT_GET_SOURCE} if explicit else {}),
            })
    return out


def public_seller(seller: dict[str, Any], *, hub_url: str = "", now: float | None = None
                  ) -> dict[str, Any]:
    """One seller as the public listing shows it: every probed route with its result, so a
    route that is not served says why."""
    fresh = is_fresh(seller.get("observed_at") or "", now)
    served = {r["url"] for r in served_routes([seller], hub_url=hub_url, now=now)}
    return {
        "origin": seller["origin"],
        "name": seller.get("name") or seller["origin"],
        "tier": TIER,
        "status": "observed",
        "discovery_url": seller.get("discovery_url") or "",
        "observed_at": seller.get("observed_at") or "",
        "observed_by": hub_url,
        "fresh": fresh,
        "pinned_pay_to": seller.get("pinned_pay_to") or "",
        "consent": public_consent(seller.get("consent") or {}),
        "last_error": seller.get("last_error") or "",
        "outside_records": outside_records(seller["origin"]),
        "routes": [{**r, "served": r["url"] in served,
                    "outside_checks": outside_checks(r["url"], r.get("method") or "POST")}
                   for r in seller.get("routes") or []],
        "routes_served": len(served),
    }


def _tokens(text: str) -> set[str]:
    return {t for t in "".join(c if c.isalnum() else " " for c in text.lower()).split() if len(t) > 2}


# ── Delivery floor (spec §2.7, buyer-set, off by default) ─────────────


@dataclass
class DeliveryFloorParams:
    """Query parameters for observed-route delivery filtering."""

    max_age_days: int | None = None
    min_paid: int | None = None
    min_rate: float | None = None
    include_no_paid_test: bool = False
    include_record_not_read: bool = False

    @property
    def requested(self) -> bool:
        return (
            self.max_age_days is not None
            or self.min_paid is not None
            or self.min_rate is not None
            or self.include_no_paid_test
            or self.include_record_not_read
        )

    @property
    def filters(self) -> bool:
        return self.max_age_days is not None or (self.min_paid is not None and self.min_rate is not None)


def parse_delivery_floor_params(
    *,
    max_age_days: int | None = None,
    min_paid: int | None = None,
    min_rate: float | None = None,
    include_no_paid_test: bool = False,
    include_record_not_read: bool = False,
) -> DeliveryFloorParams:
    """Validate search query parameters for the delivery floor."""
    from fastapi import HTTPException

    if max_age_days is not None and (max_age_days < 1 or max_age_days > 3660):
        raise HTTPException(422, "delivery_max_age_days must be between 1 and 3660")
    if min_paid is not None and min_paid < 1:
        raise HTTPException(422, "delivery_min_paid must be at least 1")
    if min_rate is not None and not (0.0 <= min_rate <= 1.0):
        raise HTTPException(422, "delivery_min_rate must be between 0 and 1")
    if (min_paid is None) ^ (min_rate is None):
        raise HTTPException(422, "delivery_min_paid and delivery_min_rate must be set together")
    return DeliveryFloorParams(
        max_age_days=max_age_days,
        min_paid=min_paid,
        min_rate=min_rate,
        include_no_paid_test=include_no_paid_test,
        include_record_not_read=include_record_not_read,
    )


def _record_age_s(read_at: str, now: float | None = None) -> float | None:
    stamp = _parse_iso(read_at)
    if stamp is None:
        return None
    return max(0.0, (now if now is not None else time.time()) - stamp)


def delivery_record_is_due(row: dict[str, Any], now: float | None = None) -> bool:
    attempted = str(row.get("attempted_at") or row.get("read_at") or "")
    stamp = _parse_iso(attempted)
    if stamp is None:
        return True
    return (now if now is not None else time.time()) - stamp >= delivery_record_interval_s()


#: The longest stop a Retry-After may ask for.
MAX_RETRY_AFTER_S = 86_400.0


def _retry_after_s(headers: dict[str, Any] | None, now: float) -> float | None:
    """Seconds a 402 or 429 asked to wait: a number, or an HTTP date (RFC 9110), at most a day.

    Uncapped, a very large number overflowed the timestamp of the stop, so neither the stop
    nor the attempt was saved and the next cycle asked again.
    """
    raw = next((v for k, v in (headers or {}).items() if str(k).lower() == "retry-after"), None)
    text = str(raw or "").strip()
    if re.fullmatch(r"[0-9]+", text):
        return MAX_RETRY_AFTER_S if len(text) > 9 else min(float(text), MAX_RETRY_AFTER_S)
    stamp = _parse_iso(text)
    if stamp is None:
        try:
            stamp = parsedate_to_datetime(text).timestamp()
        except (TypeError, ValueError, OverflowError):
            return None
    return min(max(0.0, stamp - now), MAX_RETRY_AFTER_S)


def delivery_reads_halted(db: Any, now: float | None = None) -> bool:
    until = db.delivery_reads_halted_until()
    stamp = _parse_iso(until)
    if stamp is None:
        return False
    return stamp > (now if now is not None else time.time())


def _halt_delivery_reads(db: Any, *, status: int, headers: dict[str, Any] | None, now: float) -> None:
    base = now + delivery_record_interval_s()
    extra = _retry_after_s(headers, now)
    if extra is not None:
        base = max(base, now + extra)
    db.set_delivery_reads_halted_until(_now_iso_ms(base))


def delivery_record_is_usable(row: dict[str, Any], now: float | None = None) -> bool:
    read_at = str(row.get("read_at") or "")
    age = _record_age_s(read_at, now)
    return age is not None and age <= delivery_record_ttl_s() and bool(row.get("record"))


def _network_matches(record_network: str, route_network: str) -> bool:
    if not record_network or not route_network:
        return False
    return record_network.strip().lower() == route_network.strip().lower()


def _url_matches(a: str, b: str) -> bool:
    return isinstance(a, str) and isinstance(b, str) and a.rstrip("/") == b.rstrip("/")


def _slim_evidence_age(raw: Any) -> dict[str, str] | None:
    if not isinstance(raw, dict):
        return None
    out: dict[str, str] = {}
    for key in ("last_delivered_at", "last_paid_test_at"):
        value = raw.get(key)
        if isinstance(value, str) and value:
            out[key] = value
    return out or None


def _slim_delivery(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    out: dict[str, Any] = {}
    for key in ("paid_attempts", "delivered", "window_days"):
        if key in raw:
            out[key] = raw[key]
    return out or None


def _slim_verified_pay_to(entries: Any) -> list[dict[str, str]]:
    if not isinstance(entries, list):
        return []
    out: list[dict[str, str]] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        net = str(entry.get("network") or "").strip()
        pay = str(entry.get("pay_to") or "").strip()
        if net or pay:
            out.append({"network": net, "pay_to": pay})
    return out


def _named_networks(entries: Any) -> list[str]:
    if not isinstance(entries, list):
        return []
    return [str(e["network"]) for e in entries if isinstance(e, dict) and e.get("network")]


def _names_the_network(payload: dict[str, Any], network: str) -> bool:
    """Whether the paid tests in this answer were bought on the route's network.

    ``verified_terms`` are the terms of the last delivery. An answer without one still names
    the network of each purchase, so a route that was paid and never delivered stays judged.
    """
    terms = payload.get("verified_terms")
    if isinstance(terms, dict) and terms.get("network"):
        return _network_matches(str(terms["network"]), network)
    named = _named_networks(payload.get("l1_purchases")) + _named_networks(payload.get("verified_pay_to_by_network"))
    return any(_network_matches(name, network) for name in named)


def _shows_paid_tests(slim: dict[str, Any]) -> bool:
    return bool(slim.get("evidence_age")) or (slim.get("delivery") or {}).get("paid_attempts") not in (None, 0)


def parse_vet402_check(
    payload: Any,
    *,
    url: str,
    method: str,
    network: str,
) -> dict[str, Any] | None:
    """A vet402 /api/v1/check body stored and shown; ``None`` if it is for another route."""
    if not isinstance(payload, dict):
        return None
    verb = str(method or "POST").upper()
    answered_url, record_method = payload.get("canonical_url"), str(payload.get("method") or "").upper()
    if payload.get("not_in_catalog") is True:
        # Such an answer names no route; one that names another route is not about this one.
        if (answered_url and not _url_matches(answered_url, url)) or (record_method and record_method != verb):
            return None
        slim = {
            "not_in_catalog": True,
            "rules_version": str(payload.get("rules_version") or ""),
        }
        evidence = _slim_evidence_age(payload.get("evidence_age"))
        if evidence:
            slim["evidence_age"] = evidence
        delivery = _slim_delivery(payload.get("delivery"))
        if delivery:
            slim["delivery"] = delivery
        verified = _slim_verified_pay_to(payload.get("verified_pay_to_by_network"))
        if verified:
            slim["verified_pay_to_by_network"] = verified
        return slim
    if not _url_matches(answered_url, url) or record_method != verb:
        return None
    if payload.get("network_unmatched") is True:
        slim: dict[str, Any] = {
            "not_in_catalog": False,
            "network_unmatched": True,
            "rules_version": str(payload.get("rules_version") or ""),
        }
        verified = _slim_verified_pay_to(payload.get("verified_pay_to_by_network"))
        if verified:
            slim["verified_pay_to_by_network"] = verified
        return slim
    slim = {
        "not_in_catalog": bool(payload.get("not_in_catalog")),
        "rules_version": str(payload.get("rules_version") or ""),
    }
    evidence = _slim_evidence_age(payload.get("evidence_age"))
    if evidence:
        slim["evidence_age"] = evidence
    delivery = _slim_delivery(payload.get("delivery"))
    if delivery:
        slim["delivery"] = delivery
    verified = _slim_verified_pay_to(payload.get("verified_pay_to_by_network"))
    if verified:
        slim["verified_pay_to_by_network"] = verified
    if _shows_paid_tests(slim) and not _names_the_network(payload, network):
        return None  # paid tests on another network, or on one the answer does not name
    return slim


def _record_network(route: dict[str, Any], record: dict[str, Any] | None) -> str:
    """The network whose record is held: the listed one, unless another offered one was read."""
    return str((record or {}).get("network") or route.get("network") or "")


def _record_is_for_offered_network(route: dict[str, Any], record: dict[str, Any] | None) -> bool:
    """False once the seller stops offering the network the held record was read on."""
    offered = [str(route.get("network") or ""), *(route.get("other_networks") or [])]
    return _record_network(route, record) in offered


def _networks_to_try(payload: dict[str, Any], record: dict[str, Any], route: dict[str, Any]) -> list[str]:
    """Where else to read when the listed network has no paid test: the other networks the
    ``402`` offers, and only those on which the outside service says it lists this route."""
    if record.get("not_in_catalog") is True or _shows_paid_tests(record):
        return []
    siblings = payload.get("same_resource_listings")
    if not isinstance(siblings, list):
        return []
    verb = str(route.get("method") or "POST").upper()
    listed = {
        str(row.get("network") or "").strip().lower() for row in siblings
        if isinstance(row, dict) and str(row.get("method") or "").upper() == verb
    }
    return [n for n in route.get("other_networks") or [] if isinstance(n, str) and n.lower() in listed]


def _verified_pay_to_on_network(record: dict[str, Any], network: str, pay_to: str) -> bool:
    entries = record.get("verified_pay_to_by_network")
    if not isinstance(entries, list) or not pay_to:
        return False
    want_net = network.strip().lower()
    want_pay = pay_to.strip().lower()
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if (
            str(entry.get("network") or "").strip().lower() == want_net
            and str(entry.get("pay_to") or "").strip().lower() == want_pay
        ):
            return True
    return False


def _evidence_stamp_ok(value: Any, *, now: float) -> bool:
    if not isinstance(value, str):
        return True
    stamp = _parse_iso(value)
    if stamp is None:
        return False
    return stamp <= now


def classify_delivery_floor(
    record: dict[str, Any] | None,
    *,
    params: DeliveryFloorParams,
    now: float | None = None,
    read_at: str = "",
    read_failed: bool = False,
) -> str:
    clock = now if now is not None else time.time()
    if record is None or read_failed:
        return "record_not_read"
    if not delivery_record_is_usable({"read_at": read_at, "record": record}, now):
        return "record_not_read"
    if record.get("not_in_catalog") is True or record.get("network_unmatched") is True:
        return "no_paid_test"
    evidence = record.get("evidence_age")
    if isinstance(evidence, dict):
        for key in ("last_delivered_at", "last_paid_test_at"):
            if not _evidence_stamp_ok(evidence.get(key), now=clock):
                return "record_not_read"
    evidence = record.get("evidence_age")
    if not isinstance(evidence, dict) or not evidence.get("last_paid_test_at"):
        return "no_paid_test"
    if params.min_paid is not None and params.min_rate is not None:
        delivery = record.get("delivery")
        if not isinstance(delivery, dict):
            return "record_not_read"
        paid = delivery.get("paid_attempts")
        if not isinstance(paid, int) or isinstance(paid, bool) or paid < 0:
            return "record_not_read"
        if paid == 0:
            return "below_floor"
        delivered = delivery.get("delivered")
        if not isinstance(delivered, int) or isinstance(delivered, bool) or not 0 <= delivered <= paid:
            return "record_not_read"
        if paid < params.min_paid or (delivered / paid) < params.min_rate:
            return "below_floor"
    if params.max_age_days is not None:
        evidence = record.get("evidence_age")
        if not isinstance(evidence, dict):
            return "record_not_read"
        last = evidence.get("last_delivered_at")
        if not isinstance(last, str):
            return "below_floor"
        stamp = _parse_iso(last)
        if stamp is None:
            return "record_not_read"
        age_days = ((now if now is not None else time.time()) - stamp) / 86_400.0
        if age_days > params.max_age_days:
            return "below_floor"
    return "meets_floor"


def _delivery_record_public(
    route: dict[str, Any],
    *,
    record: dict[str, Any] | None,
    state: str,
    read_at: str,
    now: float | None,
) -> dict[str, Any]:
    age = _record_age_s(read_at, now)
    network = _record_network(route, record)
    out: dict[str, Any] = {
        "by": "vet402",
        "state": state,
        # The network the record is about. It can differ from the listed one when the seller's
        # 402 takes payment on several.
        "network": network,
        # The exact URL read: unlike the listing's link it also names the network.
        "check": _outside_check_url(route["url"], str(route.get("method") or "POST").upper(), network),
        "rules_version": str((record or {}).get("rules_version") or ""),
        "read_at": read_at,
    }
    if age is not None:
        out["record_age_s"] = round(age, 3)
    if record:
        evidence = _slim_evidence_age(record.get("evidence_age"))
        if evidence:
            out["evidence_age"] = evidence
        delivery = _slim_delivery(record.get("delivery"))
        if delivery:
            out["delivery"] = delivery
        if "not_in_catalog" in record:
            out["not_in_catalog"] = record["not_in_catalog"]
        if record.get("network_unmatched") is True:
            out["network_unmatched"] = True
    out["verified_pay_to_on_network"] = _verified_pay_to_on_network(
        record or {}, network, str(route.get("pay_to") or ""),
    )
    return out


def apply_delivery_floor(
    routes: list[dict[str, Any]],
    params: DeliveryFloorParams,
    db: Any,
    *,
    now: float | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Filter observed routes that already matched intent and budget.

    Routes of sellers that have not agreed to the record are left out first, before any record
    is looked at (``seller_not_agreed``)."""
    kept: list[dict[str, Any]] = []
    excluded = {state: 0 for state in DELIVERY_FLOOR_EXCLUDED}
    agreed = delivery_record_origins(db)
    for route in routes:
        if route.get("seller") not in agreed:
            excluded[SELLER_NOT_AGREED] += 1
            continue
        try:
            cached = db.get_observed_delivery_record(route["url"], route.get("method") or "POST")
        except Exception:  # noqa: BLE001 - a cache read must never fail search
            cached = None
        record = (cached or {}).get("record")
        read_at = str((cached or {}).get("read_at") or "")
        read_failed = bool((cached or {}).get("read_failed"))
        if not _record_is_for_offered_network(route, record):
            record = None
        state = classify_delivery_floor(
            record, params=params, now=now, read_at=read_at, read_failed=read_failed,
        )
        row = {
            **route,
            "delivery_record": _delivery_record_public(
                route, record=record, state=state, read_at=read_at, now=now,
            ),
        }
        passthrough = (
            state == "meets_floor"
            or (state == "no_paid_test" and params.include_no_paid_test)
            or (state == "record_not_read" and params.include_record_not_read)
        )
        if passthrough:
            kept.append(row)
        else:
            excluded[state] += 1
    return kept, excluded


def search_delivery_floor_meta(
    params: DeliveryFloorParams,
    *,
    applied: bool,
    floor_enabled: bool | None = None,
) -> dict[str, Any]:
    enabled = delivery_floor_enabled() if floor_enabled is None else floor_enabled
    out: dict[str, Any] = {"applied": applied}
    if params.max_age_days is not None:
        out["delivery_max_age_days"] = params.max_age_days
    if params.min_paid is not None:
        out["delivery_min_paid"] = params.min_paid
        out["delivery_min_rate"] = params.min_rate
    if params.include_no_paid_test:
        out["include_observed_no_paid_test"] = True
    if params.include_record_not_read:
        out["include_observed_record_not_read"] = True
    if not applied and params.requested:
        if not enabled:
            out["note"] = (
                "Delivery floor parameters were ignored because AIMARKET_OBSERVED_DELIVERY_FLOOR is off."
            )
        elif not params.filters:
            out["note"] = (
                "No delivery_max_age_days or delivery_min_paid/delivery_min_rate were set; "
                "observed routes were not filtered."
            )
    return out


async def _fetch_vet402_check(url: str, *, hub_url: str = "", request: Any = None) -> dict[str, Any]:
    request = request or _default_request
    return await request("GET", url, _request_headers(hub_url), MAX_DELIVERY_RECORD_BYTES, None)


def _save_failed_delivery_read(
    db: Any,
    route: dict[str, Any],
    *,
    cached: dict[str, Any] | None,
    attempted_at: str,
) -> None:
    prior = cached.get("record") if cached else {}
    db.save_observed_delivery_record(
        route["url"],
        route.get("method") or "POST",
        record=prior if isinstance(prior, dict) else {},
        read_at=str((cached or {}).get("read_at") or ""),
        read_failed=True,
        rules_version=str((prior or {}).get("rules_version") or ""),
        attempted_at=attempted_at,
    )


async def _read_vet402_record(
    route: dict[str, Any], *, hub_url: str = "", request: Any = None,
) -> tuple[dict[str, Any] | None, int, Any]:
    """This route's record, the status that ended the read, and that reply's headers.

    One request, for the listed network. If that network has no paid test and the answer names
    another network the seller also offers, that one is read too, so a route paid on Base and
    listed on Ethereum is not reported as never paid. The record names the network it is about in
    ``network``. ``None`` is a failed read: an extra read that fails must not turn into "no paid
    test".
    """
    method = str(route.get("method") or "POST")
    listed = str(route.get("network") or "")
    first: dict[str, Any] | None = None
    pending = [listed]
    status, headers = 0, None
    while pending:
        network = pending.pop(0)
        checks = outside_checks(route["url"], method, network)
        check_url = next(c["url"] for c in checks if c["by"] == "vet402")
        reply = await _fetch_vet402_check(check_url, hub_url=hub_url, request=request)
        status, headers = int(reply.get("status") or 0), reply.get("headers")
        payload = reply.get("json")
        if status != 200 or not isinstance(payload, dict):
            return None, status, headers
        record = parse_vet402_check(payload, url=route["url"], method=method, network=network)
        if record is None:
            return None, status, headers
        # Kept with the record, so a listing that later quotes another network does not borrow it.
        record["network"] = network
        if first is None:
            first = record
            pending = _networks_to_try(payload, record, route)
        elif _shows_paid_tests(record):
            return record, status, headers
    return first, status, headers


async def refresh_delivery_records_due(
    db: Any,
    *,
    hub_url: str = "",
    request: Any = None,
    now: float | None = None,
    routes: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Read vet402 check URLs for observed routes, at most once per route per interval."""
    stamp = now if now is not None else time.time()
    summary: dict[str, Any] = {"read": 0, "skipped": 0, "halted": None}
    if not delivery_floor_enabled() or not outside_recorders():
        summary["disabled"] = True
        return summary
    if routes is None:
        routes = served_routes(db.list_observed_sellers(), hub_url=hub_url, now=stamp)
    # Only the routes of sellers that agreed are read and kept: no record is fetched or held for
    # a seller that declined, and one it withdraws is pruned here as well.
    agreed = delivery_record_origins(db)
    left_out = sum(1 for r in routes if r.get("seller") not in agreed)
    routes = [r for r in routes if r.get("seller") in agreed]
    if left_out:
        summary[SELLER_NOT_AGREED] = left_out
    active = {(r["url"], r.get("method") or "POST") for r in routes}
    db.prune_observed_delivery_records(active)
    if delivery_reads_halted(db, stamp):
        summary["skipped"] += len(routes)
        return summary
    halt = False
    for route in routes:
        method = route.get("method") or "POST"
        if halt:
            summary["skipped"] += 1
            continue
        cached = db.get_observed_delivery_record(route["url"], method)
        if cached and not delivery_record_is_due(cached, stamp):
            summary["skipped"] += 1
            continue
        if "vet402" not in outside_recorders() or not outside_checks(route["url"], method):
            summary["skipped"] += 1
            continue
        attempted_at = _now_iso_ms(stamp)
        parsed, status, headers = await _read_vet402_record(route, hub_url=hub_url, request=request)
        if status in (402, 429):
            summary["halted"] = status
            _halt_delivery_reads(db, status=status, headers=headers, now=stamp)
            halt = True
        if parsed is None:
            _save_failed_delivery_read(db, route, cached=cached, attempted_at=attempted_at)
            continue
        db.save_observed_delivery_record(
            route["url"],
            method,
            record=parsed,
            read_at=attempted_at,
            read_failed=False,
            rules_version=str(parsed.get("rules_version") or ""),
            attempted_at=attempted_at,
        )
        summary["read"] += 1
    return summary


def search_routes(routes: list[dict[str, Any]], intent: str, *, budget: float | None = None,
                  limit: int | None = 10) -> list[dict[str, Any]]:
    """Observed routes for a search, ranked by how many words of the intent they carry.

    Plain word overlap on the seller's own text and URL path, not the catalogue's semantic
    ranker: these rows are not catalogue rows, and an empty intent lists them in order.
    """
    wanted = _tokens(intent or "")
    scored = []
    for route in routes:
        if budget is not None and route.get("price_usd") is not None and route["price_usd"] > budget:
            continue
        if not wanted:
            scored.append((0.0, route))
            continue
        have = _tokens(f"{route.get('description', '')} {urlparse(route['url']).path} "
                       f"{route.get('seller_name', '')}")
        hits = len(wanted & have)
        if hits:
            scored.append((hits / len(wanted), route))
    scored.sort(key=lambda pair: -pair[0])
    if limit is None:
        cap = len(scored)
    else:
        cap = max(0, limit)
    return [{**route, "score": round(score, 3)} for score, route in scored[:cap]]


# ── The cycle ────────────────────────────────────────────────────────


async def observe_due(db: Any, *, hub_url: str = "", origin: str = "", force: bool = False,
                      request: Any = None, now: float | None = None) -> dict[str, Any]:
    """Observe every seller whose last observation is older than the interval. ``origin``
    takes that seller now; ``force`` takes every seller now (both are the operator asking).
    Sellers are taken one at a time, routes one at a time: the point is to cost each seller
    as little as possible."""
    summary: dict[str, Any] = {"observed": 0, "routes_served": 0, "errors": {}}
    if not enabled():
        summary["disabled"] = True
        return summary
    for seller in db.list_observed_sellers():
        if origin and seller["origin"] != origin:
            continue
        if not origin and not force and not is_due(seller, now):
            continue
        try:
            observation = await observe_seller(seller, hub_url=hub_url, request=request, now=now)
        except Exception as exc:  # noqa: BLE001 - one seller must never stop the cycle
            logger.warning("observed seller %s: observation failed: %s", seller["origin"], exc)
            summary["errors"][seller["origin"]] = str(exc)[:200]
            continue
        db.save_observed_seller_observation(seller["origin"], observation)
        summary["observed"] += 1
        summary["routes_served"] += sum(1 for r in observation["routes"] if r.get("listed"))
        if observation.get("last_error"):
            summary["errors"][seller["origin"]] = observation["last_error"]
    if delivery_floor_enabled():
        try:
            summary["delivery_records"] = await refresh_delivery_records_due(
                db, hub_url=hub_url, request=request, now=now,
            )
        except Exception as exc:  # noqa: BLE001 - records must never stop observation
            logger.warning("observed delivery records: cycle failed: %s", exc)
            summary["delivery_records"] = {"error": str(exc)[:200]}
    return summary
