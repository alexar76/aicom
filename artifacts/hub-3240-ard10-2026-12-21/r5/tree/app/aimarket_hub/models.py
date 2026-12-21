"""Data models for hub entities — capabilities, peers, stats."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from aimarket_hub.catalog import protocol_tool_name

# The caller's own word for why it made a call ("feed", "home-weather"), shown on the live
# feed next to the capability. Two calls to the same capability seconds apart read as one
# action charged twice; this says which was which. It is the caller's claim, not something
# the hub checked, and it is published — so only a short slug survives. Prose, a URL or an
# address is dropped, not stored and not refused.
_PURPOSE_RE = re.compile(r"[a-z][a-z0-9-]{0,23}")


def normalize_purpose(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    slug = value.strip().lower()
    return slug if _PURPOSE_RE.fullmatch(slug) else ""


@dataclass
class Capability:
    """A single AI capability indexed by the hub."""

    capability_id: str
    product_id: str
    name: str
    version: str = "v1"
    description: str = ""
    input_schema: dict[str, Any] = field(default_factory=dict)
    output_schema: dict[str, Any] = field(default_factory=dict)
    price_per_call_usd: float = 0.35
    p50_latency_ms: int = 3000
    success_rate_30d: float = 0.97
    source_hub: str = "local"
    source_hub_name: str = ""
    routed_price_usd: float | None = None
    routing_fee_bps: int = 0
    trust_score: float = 0.0
    agent: str = ""
    prompt_template: str = ""
    invoke_url: str = ""
    publisher_id: str = ""
    payout_address: str = ""
    provider_pubkey: str = ""
    stake_usd: float = 0.0
    is_demo: bool = False
    # Federated rows only: the peer's own URL for this tool (manifest `tools[].endpoint`, same
    # origin as the peer). Routed calls POST the bare input there. Never set for local rows.
    peer_endpoint: str = ""
    # Written by this hub only after checking the manifest signature and freshness.
    # Never copied from a peer's tool metadata or inferred from a later crawl attempt.
    catalogue_evidence: dict[str, Any] = field(default_factory=dict)
    # Peer rows only: until when this row may be served, when the peer stated a validity shorter
    # than the hub's own bound (database._SERVABLE). None = the hub's bound alone.
    serve_until: str | None = None
    # Sample requests a buyer might make that this capability serves, written by its publisher (manifest field
    # `representative_queries`, cleaned by clean_representative_queries). ARD 1.0 indexes a resource by these
    # (`representativeQueries`, §4.2); the hub publishes them and never writes them for somebody else's listing.
    representative_queries: list[str] = field(default_factory=list)
    # Federated rows only: the publisher hub's own signed ARD entry for this capability (identifier, type, url, digest,
    # version, trustManifests), as its signed v2 manifest stated it and this hub verified it under the peer's pinned
    # key (ai_catalog.verified_publisher_entry). Lets this hub list the capability under the publisher's urn:air name
    # instead of a projected one (ARD 1.0 Appendix C: preserve it exactly). Empty when absent or not verified.
    publisher_entry: dict[str, Any] = field(default_factory=dict)

    def tool_name(self) -> str:
        return protocol_tool_name(self)


REPRESENTATIVE_QUERIES_MAX = 5
REPRESENTATIVE_QUERY_LENGTH = (3, 160)
_QUERY_SPACE = re.compile(r"\s+")
_QUERY_REFUSED = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f<>]|://")  # tab and newlines collapse


def clean_representative_queries(raw: Any) -> list[str]:
    """A publisher's `representative_queries` as this hub stores and republishes them: up to five plain-text
    strings of 3 to 160 characters, whitespace collapsed, duplicates (ignoring case) dropped. A string with a
    control character, an angle bracket or a URL is dropped rather than repaired, and anything that is not a
    list of strings gives no queries: these are republished verbatim to other hubs and ARD clients."""
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    low, high = REPRESENTATIVE_QUERY_LENGTH
    for item in raw[:20]:
        if not isinstance(item, str) or _QUERY_REFUSED.search(item):
            continue
        text = _QUERY_SPACE.sub(" ", item).strip()
        if not low <= len(text) <= high or text.casefold() in seen:
            continue
        seen.add(text.casefold())
        out.append(text)
        if len(out) == REPRESENTATIVE_QUERIES_MAX:
            break
    return out


@dataclass
class Peer:
    """A known peer hub."""

    url: str
    name: str
    capabilities_count: int = 0
    last_crawl: str = ""
    trust_score: float = 0.0
    well_known_url: str = ""
    manifest_url: str = ""
    public_key: str = ""
    depth: int = 0  # BFS depth from seed
    discoverer: str = ""  # Which hub told us about this one
    categories: list[str] = field(default_factory=list)  # self-declared well-known categories
    trusted: bool = False  # operator-approved (or seed-pinned): manifests indexed only if True
    status: str = "active"  # active | key_mismatch | …
    pin_reject_reason: str = ""  # e.g. peer rejected: key changed
    advertised_public_key: str = ""  # last seen key that failed the pin check
    # ── Post-quantum identity (migration 029) ───────────────────────────────────
    # Pinned on FIRST SIGHT, exactly like `public_key`. An unpinned PQ key authenticates the
    # document and not the peer, so this column is what makes requiring PQ mean anything.
    pq_public_key: str = ""
    advertised_pq_public_key: str = ""  # last PQ key that failed the pin check
    first_seen: str = ""  # UTC ISO-8601 of first contact; "" for peers predating migration 023
    # ── What the PEER says about itself (migration 028) ──────────────────────────
    # Read from its own /.well-known/ai-market.json on every successful crawl. None of it
    # is a fact this hub established, which is why it is served under a `declared` envelope
    # and why `declared_id` can never become an identity — see aimarket_hub/peer_identity.
    description: str = ""
    hub_version: str = ""
    declared_id: str = ""  # ecosystem.product / ecosystem.project — a CLAIM, not an id
    mcp_endpoint: str = ""  # display only; routing resolves it live per invoke
    # ── What the peer says it has ON CHAIN (migration 030) ───────────────────────
    # Its escrow contract and settlement wallet, as declared in its own well-known and
    # bounded by contracts_declaration.sanitize. A claim like every other `declared_`
    # field — but the only one that is CHECKABLE by a third party, because an address
    # either holds code and has transactions or it does not. Re-exported in our peers
    # list so a monitor two hops away can check it without reaching the peer itself.
    declared_contracts: dict = field(default_factory=dict)


@dataclass
class InvocationStat:
    """A recorded invocation for stats/live feed."""

    capability_id: str
    product_id: str
    source_hub: str
    price_usd: float
    latency_ms: int
    success: bool
    timestamp: str
    consumer_hub: str = "local"
    # ok | fail | incomplete | refused. ``incomplete`` is a caller that did not send
    # what the capability needs — its own mark on the tape and its own counter, NOT a
    # refusal by anybody; ``refused`` is a policy decision (quota, plan, block). Both
    # stay on the tape and neither is scored. Empty → derived from ``success``.
    outcome: str = ""
    # What the write site decided about the caller (ecosystem.CALLER_CLASSES); '' = the
    # label decides at read time. Never the address or wallet itself.
    caller_class: str = ""
    # The caller's public label for the call (normalize_purpose); '' = not given.
    purpose: str = ""
    # Stable public failure code. Never store arbitrary provider response text here.
    failure_reason: str = ""


@dataclass
class ReputationEvent:
    """A signed reputation attestation."""

    event_type: str  # invocation_success, invocation_failure, bond_update
    provider_hub: str
    capability_id: str | None
    timestamp: str
    price_usd: float
    latency_ms: int
    consumer_hub: str
    signature: str
