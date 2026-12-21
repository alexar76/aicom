"""Agentic Resource Discovery (ARD 1.0): this hub's catalogue in the ARD formats.

ARD 1.0 (https://agenticresourcediscovery.org/spec/, released 2026-12-17; repository
ards-project/ard-spec, spec/ard.md) describes how agentic resources are published, found and
searched across federated registries. Its predecessor was a set of Internet-Drafts submitted to
the IETF DAWN working group on 2026-10-30 (draft-bu-dawn-ard-discovery-00 and companions); this
module served those drafts from hub 3.18.0 until 3.24.0.

In 1.0 an ARD entry is an AI Catalog catalog entry (aimarket_hub/ai_catalog.py) that may carry
further discovery terms, chiefly ``representativeQueries``. So:

* the well-known document at ``/.well-known/ard.json`` is the hub's AI Catalog document, the
  same bytes as ``/.well-known/ai-catalog.json`` (spec §5.1: a consumer reads both names);
* trust is AI Catalog's ``trustManifests``: an array of manifests, each naming a
  ``contributor``, signed by the hub under ``did:web:<host>`` (spec §4.5);
* identifiers follow ``urn:air:<publisher>:<name>[:<kind>]`` (spec Appendix C).

This module is a door, not a second protocol. Nothing here sells, prices or routes: every entry
describes an AIMarket Protocol v2 capability, and a buyer calls it the v2 way
(``POST /ai-market/v2/invoke``). What ARD adds is a way for a client that knows only ARD to find
this hub and what it lists.

The registry at ``/ard/v1`` lists the catalogue: one entry per sellable capability, typed
``application/vnd.aimarket.capability+json`` and pointing at a descriptor this hub serves. An
entry this hub publishes (``source_hub`` = local) is ``urn:air:<host>:…`` and carries the hub's signed trust
manifest; an entry it copies from an admitted peer or a provider is named by a URL under this hub, names its
publisher, and is not signed, because this hub is not its publisher (§4.5.1).

Search reuses the hub's own catalogue search, so ARD clients see exactly the offers the HTTP,
MCP and A2A doors show. The ``score`` is that search's relevance (lexical plus the multilingual
concept match) scaled to 0..100; it ranks text, not trust (§5.3.2).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from urllib.parse import quote, urlencode, urlparse

# --- names ----------------------------------------------------------------------------

SPEC = "ARD 1.0"
WELL_KNOWN_PATH = "/.well-known/ard.json"
DID_PATH = "/.well-known/did.json"
REGISTRY_PATH = "/ard/v1"

#: The well-known document is an AI Catalog document (spec §5.1).
MANIFEST_MEDIA_TYPE = "application/ai-catalog+json"
REGISTRY_TYPE = "application/ai-registry+json"
A2A_CARD_TYPE = "application/a2a-agent-card+json"
MCP_CARD_TYPE = "application/mcp-server-card+json"
#: The MCP Server Card of the MCP extension (SEP-2127), at ``<streamable-http-url>/server-card``;
#: the same path as ai_catalog.SERVER_CARD_PATH (that module imports this one).
MCP_SERVER_CARD_PATH = "/mcp/server-card"
#: The older card: tools listed for scanners, the endpoint only in its description.
LEGACY_MCP_CARD_PATH = "/.well-known/mcp/server-card.json"
# The discovery document of draft-artamokhov-dawn-marketplace-discovery is plain JSON.
DISCOVERY_DOCUMENT_TYPE = "application/json"
# Not registered with IANA. Registration follows if anyone outside this protocol reads it.
CAPABILITY_TYPE = "application/vnd.aimarket.capability+json"
DID_MEDIA_TYPE = "application/did+json"
PROBLEM_MEDIA_TYPE = "application/problem+json"
#: Registry API errors: the OpenAPI ``Error`` object ({errorCode, message}) as application/json.
ERROR_MEDIA_TYPE = "application/json"

ARD_CONTEXT = "https://agenticresourcediscovery.org/context/v1"
PROBLEM_BASE = "https://agenticresourcediscovery.org/problems/"
KEY_FRAGMENT = "hub-ed25519"
PQ_KEY_FRAGMENT = "hub-ml-dsa-65"

#: Where this hub names what it lists but does not publish (AI Catalog "Catalog Projection"; ARD 1.0 §4.5.1): a
#: URL under this hub, resolved by the AI Catalog door to the capability's descriptor.
PROJECTED_IDS_PATH = "/ai-catalog/v1/ids"

#: The extension key under which an entry carries its AIMarket Protocol v2 terms (an AI Catalog
#: ``extensions`` key is reverse-DNS or a URL). ARD 1.0's ``metadata`` takes scalar values only.
EXTENSION_KEY = "dev.modelmarket.aimarket"

PAGE_SIZE_DEFAULT = 10
LIST_PAGE_SIZE_DEFAULT = 20
PAGE_SIZE_MAX = 100
FACET_LIMIT_DEFAULT = 20
FACET_LIMIT_MAX = 100
FEDERATION_MODES = ("auto", "referrals", "none")

#: Term keys this registry evaluates (spec §5.3.1), besides the derived key ``publisher`` and
#: path keys (JSONPath, RFC 9535, in the ARD Filter Path Profile). Anything else is refused
#: rather than ignored: a filter silently dropped returns entries the caller asked to exclude.
TERM_KEYS = ("type", "tags", "capabilities", "identifier", "version", "displayName", "url", "digest")
DERIVED_KEYS = ("publisher",)
FILTER_TERMS = TERM_KEYS + DERIVED_KEYS
#: Terms compared without case: media types (RFC 6838) and DNS names.
_CASELESS = {"type", "publisher"}
FACET_FIELDS = ("type", "tags", "capabilities", "publisher", "version")


class ArdError(Exception):
    """A request this registry refuses. The registry API answers with ARD's ``Error`` object
    (``errorCode``, ``message``; a closed map in ard.cddl); other doors that reuse this class
    render RFC 9457 Problem Details."""

    _TITLES = {
        400: "Invalid Argument",
        404: "Not Found",
        405: "Method Not Allowed",
        500: "Internal Error",
        501: "Not Implemented",
    }
    _CODES = {
        400: "INVALID_ARGUMENT",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        500: "INTERNAL_ERROR",
        501: "NOT_IMPLEMENTED",
    }

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail

    @property
    def code(self) -> str:
        return self._CODES.get(self.status, "INTERNAL_ERROR")

    def error(self) -> dict[str, Any]:
        """ARD 1.0's ``error-response``: exactly ``errorCode`` and ``message`` (Appendix B)."""
        return {"errorCode": self.code, "message": self.detail}

    def problem(self) -> dict[str, Any]:
        return {
            "type": PROBLEM_BASE + self.code.lower().replace("_", "-"),
            "title": self._TITLES.get(self.status, "Error"),
            "status": self.status,
            "detail": self.detail,
            "error": self.code,
        }


# --- identifiers ----------------------------------------------------------------------

def publisher_host(url: str) -> str:
    """The lower-cased host of ``url`` (no port): the ``<publisher>`` of an ``urn:air`` name."""
    try:
        host = urlparse(str(url or "")).hostname or ""
    except ValueError:
        return ""
    return host.lower().rstrip(".")


# RFC 8141 NSS characters minus ":" (it separates the ARD components) and "/" (it joins the two
# parts of this hub's names, so a "/" inside a part is %-encoded and the join stays unambiguous).
_URN_SAFE = "-._~!$&'()*+,;=@"


def urn(publisher: str, namespace: str, name: str) -> str:
    """``urn:air:<publisher>:<namespace>/<name>`` (spec Appendix C).

    The ``<name>`` component is this hub's two-part name joined by ``/``, as Appendix C advises
    a publisher that used colon-separated namespaces; no ``<kind>`` is set. Percent-encodings use
    uppercase hex digits, and the URN prefix and the publisher are lowercase.
    """
    return "urn:air:{}:{}/{}".format(
        quote(publisher.lower(), safe=_URN_SAFE),
        quote(namespace or "default", safe=_URN_SAFE),
        quote(name, safe=_URN_SAFE),
    )


def former_resource_urn(publisher: str, name: str, kind: str) -> str:
    """``urn:air:<publisher>:<name>:<kind>``: the name one of this hub's own resources had from hub
    3.18.0 to 3.26.2, written to the drafts' ``<namespace>:<agent-name>`` form.

    ARD 1.0 Appendix C reads such a string as name ``mcp`` and kind ``gateway``, which is not what the
    hub means, so since 3.26.3 the five resources are named by :func:`urn` (``mcp/gateway``), as
    Appendix C advises. Only the MCP server card is also listed under its former name, because a
    client pins it (the AID interop tester pins ``urn:air:modelmarket.dev:mcp:gateway``); that entry
    goes once the client moves.
    """
    return "urn:air:{}:{}:{}".format(*(quote(part, safe=_URN_SAFE) for part in (publisher.lower(), name, kind)))


def urn_publisher(identifier: str) -> str:
    """The ``<publisher>`` of an ``urn:air:<publisher>:<name>[:<kind>]`` identifier, lowercased;
    "" when the identifier is not in that form."""
    parts = str(identifier or "").split(":")
    if 4 <= len(parts) <= 5 and parts[0] == "urn" and parts[1] == "air" and all(parts[2:]):
        return parts[2].lower()
    return ""


def did_web(hub_url: str) -> str:
    """``did:web`` for a hub served at the root of its origin; "" otherwise.

    A hub mounted under a path (``https://example.org/hub``) has its DID document at ``/hub/.well-known/did.json``,
    which no ``did:web`` resolves to; its entries then go unsigned rather than signed under a DID nobody can resolve.
    The operator of such a hub can route the origin's ``/.well-known/did.json`` to the hub and set
    ``AIMARKET_DID_WEB_AT_ORIGIN=1``: the hub then signs as ``did:web:<host>``, the DID that ARD 1.0 binds to the
    ``urn:air:<host>:…`` names it publishes (§4.5.1). The setting asserts that route; nothing here can check it.
    """
    parsed = urlparse(str(hub_url or ""))
    if parsed.scheme != "https" or not parsed.hostname:
        return ""
    if parsed.path not in ("", "/") and not did_web_at_origin():
        return ""
    host = parsed.hostname.lower()
    if parsed.port:
        host += "%3A" + str(parsed.port)
    return "did:web:" + host


def did_web_at_origin() -> bool:
    """True when the operator states that the origin's /.well-known/did.json is this hub's (AIMARKET_DID_WEB_AT_ORIGIN)."""
    return os.environ.get("AIMARKET_DID_WEB_AT_ORIGIN", "").strip().lower() in ("1", "true", "yes", "on")


def key_id(did: str) -> str:
    return f"{did}#{KEY_FRAGMENT}"


def pq_key_id(did: str) -> str:
    return f"{did}#{PQ_KEY_FRAGMENT}"


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def b64url_decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def did_document(did: str, public_key_b64: str, pq_public_key_b64: str = "") -> dict[str, Any]:
    """The DID document a ``did:web`` resolver fetches from ``/.well-known/did.json``.

    The hub's Ed25519 key, the same key its AIMarket discovery document publishes as
    ``signer_public_key``; and, when the hub signs hybrid, its ML-DSA-65 key as an RFC 9964
    ``AKP`` JWK, the same key that document publishes as its post-quantum key. Both are
    assertion methods only: this DID signs statements about the hub's catalogue and
    authenticates nothing else.
    """
    raw = base64.b64decode(public_key_b64)
    methods = [{
        "id": key_id(did),
        "type": "JsonWebKey2020",
        "controller": did,
        "publicKeyJwk": {"kty": "OKP", "crv": "Ed25519", "x": b64url(raw)},
    }]
    if pq_public_key_b64:
        methods.append({
            "id": pq_key_id(did),
            "type": "JsonWebKey2020",
            "controller": did,
            "publicKeyJwk": {"kty": "AKP", "alg": "ML-DSA-65", "pub": b64url(base64.b64decode(pq_public_key_b64))},
        })
    return {
        "@context": ["https://www.w3.org/ns/did/v1", "https://w3id.org/security/suites/jws-2020/v1"],
        "id": did,
        "verificationMethod": methods,
        "assertionMethod": [m["id"] for m in methods],
    }


# --- canonical bytes and digests -------------------------------------------------------

def jcs(value: Any) -> bytes:
    """RFC 8785 bytes, from the canonicalizer the ecosystem's other signed documents use."""
    import awr

    return awr.jcs.canonicalize(value)


def stable_bytes(document: Any) -> bytes:
    """The bytes this hub serves for a document whose digest it publishes.

    Sorted keys and no whitespace, so the same document always hashes the same; the digest
    is over these bytes exactly as sent, never over a re-serialisation.
    """
    return json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def without_fractions(value: Any) -> Any:
    """``value`` with every number that is not an integer written as a decimal string
    (``0.01`` → ``"0.01"``, ``1e-05`` → ``"0.00001"``).

    These documents are signed over their JCS bytes. RFC 8785 serialises a fraction the way
    ECMAScript does, which implementations in other languages get wrong often enough that this
    protocol's canonicaliser refuses fractions outright; a price is also better read as the
    decimal the seller wrote than as the nearest binary double.
    """
    if isinstance(value, bool) or value is None or isinstance(value, (int, str)):
        return value
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            return None
        if value == int(value) and abs(value) < 2 ** 53:
            return int(value)
        return format(Decimal(repr(value)), "f")
    if isinstance(value, dict):
        return {str(k): without_fractions(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [without_fractions(v) for v in value]
    return str(value)


# --- entries --------------------------------------------------------------------------

def capability_descriptor(cap: Any, hub_url: str, *, display_name: str, access_mode: str,
                          identifier: str) -> dict[str, Any]:
    """What an ARD entry's ``url`` returns for one capability: its v2 terms.

    Only the facts a buyer needs to call it, and none that move on their own (measured
    success rates, latency, trust scores): the entry pins these bytes by digest, and a
    descriptor that changed every few minutes would make every published digest stale.
    """
    base = hub_url.rstrip("/")
    source = cap.source_hub or "local"
    tool = cap.tool_name()
    return {
        "identifier": identifier,
        "protocol": "aimarket-v2",
        "hub": base,
        "product_id": cap.product_id,
        "capability_id": cap.capability_id,
        "source_hub": source,
        "source_hub_name": cap.source_hub_name or None,
        "name": tool,
        "display_name": display_name,
        "description": cap.description,
        "version": cap.version,
        "input_schema": cap.input_schema or {},
        "output_schema": cap.output_schema or {},
        "price_per_call_usd": cap.price_per_call_usd,
        "routed_price_usd": cap.routed_price_usd if cap.routed_price_usd is not None else cap.price_per_call_usd,
        "routing_fee_bps": cap.routing_fee_bps,
        "access_mode": access_mode,
        "invoke": {
            "method": "POST",
            "url": f"{base}/ai-market/v2/invoke",
            "body": {"product_id": cap.product_id, "capability_id": cap.capability_id,
                     "source_hub": source, "input": {}},
        },
        "mcp": {"endpoint": f"{base}/mcp", "tool": tool},
        "a2a": {"agent_card": f"{base}/.well-known/agent-card.json"},
        "catalogue": f"{base}/ai-market/v2/manifest",
        "discovery": f"{base}/.well-known/agent-marketplace",
    }


def descriptor_url(hub_url: str, cap: Any) -> str:
    query = urlencode({"product_id": cap.product_id, "capability_id": cap.capability_id,
                       "source_hub": cap.source_hub or "local"})
    return f"{hub_url.rstrip('/')}{REGISTRY_PATH}/capability?{query}"


def projected_identifier(hub_url: str, source_hub: str, product_id: str, capability_id: str) -> str:
    """The identifier this hub assigns to a capability it lists but does not publish: a URL under this hub, stable
    for the same (source, product, capability) and resolvable (it redirects to the descriptor).

    ARD 1.0 binds an ``urn:air`` name to its publisher's domain (§4.5.1), and AI Catalog requires an operator that is
    not the publisher to use a non-``urn:air`` identifier under its own control. Naming a peer's capability
    ``urn:air:<peer host>:…`` without the peer's signature would read as squatting its namespace.
    """
    key = "\x1f".join((source_hub.rstrip("/"), product_id, capability_id)).encode("utf-8")
    return f"{hub_url.rstrip('/')}{PROJECTED_IDS_PATH}/{hashlib.sha256(key).hexdigest()[:32]}"


def capability_identifier(cap: Any, hub_url: str) -> str:
    """The identifier of one capability. One this hub publishes (``source_hub`` = local) is
    ``urn:air:<this host>:<product_id>/<capability_id>``, which maps back to a v2 invoke; one it copies from another
    hub or provider gets a projected identifier under this hub (projected_identifier)."""
    source = cap.source_hub or "local"
    if source == "local":
        return urn(publisher_host(hub_url) or "localhost", cap.product_id, cap.capability_id)
    return projected_identifier(hub_url, source, cap.product_id, cap.capability_id)


@dataclass(frozen=True)
class CapabilityEntry:
    entry: dict[str, Any]
    descriptor: bytes
    source: str
    local: bool


def capability_entry(cap: Any, hub_url: str, *, display_name: str, access_mode: str,
                     tags: list[str]) -> CapabilityEntry:
    """One catalogue capability as an ARD entry, with the descriptor bytes it pins.

    The entry is an AI Catalog catalog entry: ``identifier``, ``type``, ``url``, a ``digest`` of
    the descriptor, and the v2 terms under ``extensions`` (prices as decimal strings). It carries
    ``representativeQueries`` when the publisher gave them (manifest ``representative_queries``); the hub
    writes none for anyone, so a listing without them is reported by a conformance tool as a warning.
    """
    identifier = capability_identifier(cap, hub_url)
    descriptor = stable_bytes(capability_descriptor(
        cap, hub_url, display_name=display_name, access_mode=access_mode, identifier=identifier))
    source = cap.source_hub or "local"
    entry: dict[str, Any] = {
        "identifier": identifier,
        "displayName": display_name,
        "type": CAPABILITY_TYPE,
        "url": descriptor_url(hub_url, cap),
        "description": cap.description or "",
        "capabilities": [cap.tool_name()],
        "version": cap.version or "v1",
        "digest": digest(descriptor),
        "extensions": {EXTENSION_KEY: without_fractions({
            "protocol": "aimarket-v2",
            "product_id": cap.product_id,
            "capability_id": cap.capability_id,
            "source_hub": source,
            "price_per_call_usd": cap.price_per_call_usd,
            "access_mode": access_mode,
            "invoke_url": f"{hub_url.rstrip('/')}/ai-market/v2/invoke",
        })},
    }
    if tags:
        entry["tags"] = tags
    if not entry["description"]:
        del entry["description"]
    if cap.representative_queries:
        # The publisher's own sample requests (§4.2 SHOULD, 2-5); the hub writes none for anyone.
        entry["representativeQueries"] = list(cap.representative_queries)
    published = getattr(cap, "publisher_entry", None) or {}
    if source != "local" and published.get("trustManifests"):
        # The publisher hub's own signed entry, verified at crawl: list the capability under its urn:air name,
        # pointing at its descriptor, with its signature (Appendix C: preserve the identifier exactly). Buying
        # through this hub stays possible: the v2 terms under extensions still name this hub's invoke URL.
        entry.update({k: published[k] for k in ("identifier", "type", "url", "digest", "version")})
        entry["trustManifests"] = list(published["trustManifests"])
    if source != "local":
        # Who publishes it, as AI Catalog's Publisher object; nobody signs it here (this hub is not its publisher).
        host = publisher_host(source) or source
        entry["publisher"] = {"identifier": host, "displayName": cap.source_hub_name or host, "identityType": "dns"}
    return CapabilityEntry(
        entry=entry,
        descriptor=descriptor,
        source=hub_url.rstrip("/") if source == "local" else source.rstrip("/"),
        local=source == "local",
    )


# --- filter keys: terms, the derived key, JSONPath path keys ----------------------------

#: A path segment: ("name", member name) or ("wild", None).
Segment = tuple[str, "str | None"]

_SHORTHAND_FIRST = re.compile(r"[A-Za-z_\u0080-\U0010FFFF]")
_SHORTHAND_REST = re.compile(r"[A-Za-z0-9_\u0080-\U0010FFFF]")
_ESCAPES = {"b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "/": "/", "\\": "\\", "'": "'", '"': '"'}


def parse_path(key: str) -> list[Segment]:
    """A path key (spec §5.3.1): a JSONPath query (RFC 9535) in the ARD Filter Path Profile, that
    is the root identifier and child segments, each with one name or wildcard selector.

    Raises ArdError(400) for a query that is not well-formed, carries no segment, or is outside
    the profile (descendant segments, filter, index and slice selectors, several selectors in one
    segment, function extensions); the spec lets a registry reject those, and this one does
    rather than give any of them a meaning of its own. The first segment must name a term.
    """
    if not key.startswith("$"):
        raise ArdError(400, f"path key {key[:80]!r} does not start with $")
    segments: list[Segment] = []
    i, n = 1, len(key)

    def outside(what: str) -> ArdError:
        return ArdError(400, f"path key {key[:80]!r}: {what} is outside the ARD Filter Path Profile, "
                             "which this registry evaluates (name and wildcard selectors only)")

    def malformed(what: str) -> ArdError:
        return ArdError(400, f"path key {key[:80]!r} is not a well-formed JSONPath query: {what}")

    while i < n:
        ch = key[i]
        if ch == ".":
            if i + 1 < n and key[i + 1] == ".":
                raise outside("a descendant segment (..)")
            if i + 1 < n and key[i + 1] == "*":
                segments.append(("wild", None))
                i += 2
                continue
            j = i + 1
            if j >= n or not _SHORTHAND_FIRST.fullmatch(key[j]):
                raise malformed(f"a member name is expected at offset {j}")
            j += 1
            while j < n and _SHORTHAND_REST.fullmatch(key[j]):
                j += 1
            segments.append(("name", key[i + 1:j]))
            i = j
        elif ch == "[":
            j = i + 1
            while j < n and key[j] in " \t\n\r":
                j += 1
            if j >= n:
                raise malformed("an unclosed bracket")
            if key[j] == "*":
                selector: Segment = ("wild", None)
                j += 1
            elif key[j] in "'\"":
                quote_char, j, chars = key[j], j + 1, []
                while True:
                    if j >= n:
                        raise malformed("an unterminated string literal")
                    c = key[j]
                    if c == quote_char:
                        j += 1
                        break
                    if c == "\\":
                        if j + 1 >= n:
                            raise malformed("a dangling escape")
                        e = key[j + 1]
                        if e == "u":
                            hexdigits = key[j + 2:j + 6]
                            if not re.fullmatch(r"[0-9A-Fa-f]{4}", hexdigits):
                                raise malformed("a bad \\u escape")
                            chars.append(chr(int(hexdigits, 16)))
                            j += 6
                            continue
                        if e not in _ESCAPES or (e in "'\"" and e != quote_char):
                            raise malformed(f"the escape \\{e}")
                        chars.append(_ESCAPES[e])
                        j += 2
                        continue
                    if ord(c) < 0x20:
                        raise malformed("a control character in a string literal")
                    chars.append(c)
                    j += 1
                selector = ("name", "".join(chars))
            elif key[j] == "?":
                raise outside("a filter selector")
            elif key[j] in "-0123456789:":
                raise outside("an index or slice selector")
            else:
                raise malformed(f"an unexpected {key[j]!r} in a bracketed selector")
            while j < n and key[j] in " \t\n\r":
                j += 1
            if j < n and key[j] == ",":
                raise outside("a segment with several selectors")
            if j >= n or key[j] != "]":
                raise malformed("a bracketed selector is not closed")
            segments.append(selector)
            i = j + 1
        elif ch in "( ":
            raise outside("a function extension") if ch == "(" else malformed("whitespace outside a bracket")
        else:
            raise malformed(f"an unexpected {ch!r} at offset {i}")
    if not segments:
        raise ArdError(400, "the bare root identifier $ is not a filter key")
    if segments[0][0] != "name":
        raise ArdError(400, f"path key {key[:80]!r}: the first segment must name a term")
    return segments


def path_nodes(entry: Any, segments: list[Segment]) -> list[Any]:
    """The nodelist ``segments`` select from ``entry`` (RFC 9535 child segments)."""
    nodes = [entry]
    for kind, name in segments:
        out: list[Any] = []
        for node in nodes:
            if kind == "name":
                if isinstance(node, dict) and name in node:
                    out.append(node[name])
            elif isinstance(node, dict):
                out.extend(node.values())
            elif isinstance(node, list):
                out.extend(node)
        nodes = out
    return nodes


@dataclass(frozen=True)
class FilterKey:
    """One parsed ``filter`` key: a term, the derived ``publisher``, or a path."""
    key: str
    kind: str  # "term" | "derived" | "path"
    path: tuple[Segment, ...] = ()


def parse_key(key: str) -> FilterKey:
    if key.startswith("$"):
        return FilterKey(key, "path", tuple(parse_path(key)))
    if key in DERIVED_KEYS:
        return FilterKey(key, "derived")
    if key in TERM_KEYS:
        return FilterKey(key, "term")
    hint = ""
    if key.startswith("trustManifest"):
        hint = " (ARD 1.0 names manifests trustManifests; filter on $.trustManifests[*].contributor)"
    elif "." in key:
        hint = " (a dotted key is a term name; a path into an entry is a JSONPath key such as $.extensions)"
    raise ArdError(400, f"unsupported filter key {key[:80]!r}{hint}; this registry evaluates the terms "
                        f"{', '.join(TERM_KEYS)}, the derived key publisher, and JSONPath keys "
                        "made of name and wildcard selectors")


def key_values(entry: dict[str, Any], key: FilterKey) -> list[Any]:
    """The values a filter or facet key reads from ``entry``."""
    if key.kind == "derived":
        publisher = urn_publisher(entry.get("identifier", ""))
        return [publisher] if publisher else []
    if key.kind == "path":
        return path_nodes(entry, list(key.path))
    value = entry.get(key.key)
    if isinstance(value, list):
        return value
    return [] if value is None else [value]


def key_matches(entry: dict[str, Any], key: FilterKey, wanted: list[str]) -> bool:
    """A constraint matches when any value read equals any wanted value. Strings compare
    exactly (RFC 9535 §2.3.5.2.2 for path keys; Appendix C for identifiers), except media types
    and publisher domains, which compare without case. Arrays and objects equal no string."""
    have = [v for v in key_values(entry, key) if isinstance(v, str)]
    if key.kind != "path" and key.key in _CASELESS:
        lowered = {w.lower() for w in wanted}
        return any(v.lower() in lowered for v in have)
    return any(v in wanted for v in have)


# --- queries --------------------------------------------------------------------------

@dataclass(frozen=True)
class Query:
    text: str
    filter: dict[str, list[str]]


def _check_context(raw: Any) -> None:
    """``@context`` binds prefixes for filter keys. This registry indexes no namespaced term, so a
    context changes nothing it evaluates; it is accepted when it has a JSON-LD context's shape."""
    if not isinstance(raw, (str, dict, list)):
        raise ArdError(400, "query.@context must be a string, an object or an array")


def parse_query(raw: Any, *, text_required: bool) -> Query:
    """The ``query`` object of a search or explore request (§5.3.1), validated."""
    if raw is None and not text_required:
        return Query(text="", filter={})
    if not isinstance(raw, dict):
        raise ArdError(400, "query must be an object")
    if "@context" in raw:
        _check_context(raw["@context"])
    text = raw.get("text", "")
    if text is None:
        text = ""
    if not isinstance(text, str):
        raise ArdError(400, "query.text must be a string")
    if len(text) > 2000:
        raise ArdError(400, "query.text is longer than 2000 characters")
    if text_required and not text.strip():
        raise ArdError(400, "query.text is required for POST /search")
    return Query(text=text.strip(), filter=parse_filter(raw.get("filter")))


def parse_filter(raw: Any) -> dict[str, list[str]]:
    """``filter``: key → string or array of strings. Values OR, keys AND (§5.3.1)."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ArdError(400, "query.filter must be an object")
    out: dict[str, list[str]] = {}
    for key, value in raw.items():
        parse_key(key)
        values = [value] if isinstance(value, str) else value
        if not isinstance(values, list) or not values or not all(isinstance(v, str) for v in values):
            raise ArdError(400, f"filter {key[:80]!r} must be a string or a non-empty array of strings")
        out[key] = values
    return out


def matches_filter(entry: dict[str, Any], flt: dict[str, list[str]]) -> bool:
    return all(key_matches(entry, parse_key(key), wanted) for key, wanted in flt.items())


# --- GET /agents: the list filter expression (spec Appendix A) ----------------------------

#: Appendix A's fields. createdAfter and updatedAfter are refused: the hub's entries carry no
#: creation or update time, so either would silently match nothing.
LIST_FIELDS = ("displayName", "type", "publisherId", "identifier", "version", "tags", "capabilities")
_LIST_CLAUSE = re.compile(
    r"""\s*([A-Za-z]+)\s*(>=|<=|=|:|>|<)\s*(?:'((?:[^'\\]|\\.)*)'|"((?:[^"\\]|\\.)*)"|([^\s'"]+))\s*""")


def parse_list_filter(expression: str) -> list[tuple[str, list[str]]]:
    """``filter`` of GET /agents: clauses ``field = 'value'`` joined by AND; a value may list
    several comma-separated alternatives (OR). Fields: Appendix A's displayName (case-insensitive
    substring), type, publisherId, plus identifier, version, tags and capabilities."""
    expression = (expression or "").strip()
    if not expression:
        return []
    if len(expression) > 2000:
        raise ArdError(400, "filter is longer than 2000 characters")
    clauses: list[tuple[str, list[str]]] = []
    for part in re.split(r"\s+AND\s+", expression, flags=re.IGNORECASE):
        match = _LIST_CLAUSE.fullmatch(part)
        if not match:
            raise ArdError(400, f"filter clause {part[:80]!r} is not field = 'value'")
        field = match.group(1)
        if field in ("createdAfter", "updatedAfter"):
            raise ArdError(400, f"filter field {field} is not supported: this registry's entries carry no "
                                "creation or update time")
        if field not in LIST_FIELDS:
            raise ArdError(400, f"unsupported filter field {field!r}; this registry evaluates "
                                f"{', '.join(LIST_FIELDS)}")
        if match.group(2) not in ("=", ":"):
            raise ArdError(400, f"filter field {field} takes = (a value, or comma-separated alternatives)")
        raw = next(g for g in match.groups()[2:] if g is not None)
        values = [v.strip() for v in re.sub(r"\\(.)", r"\1", raw).split(",") if v.strip()]
        if not values:
            raise ArdError(400, f"filter field {field} has no value")
        clauses.append((field, values))
    return clauses


def matches_list_filter(entry: dict[str, Any], clauses: list[tuple[str, list[str]]]) -> bool:
    for field, values in clauses:
        if field == "displayName":
            name = str(entry.get("displayName") or "").casefold()
            if not any(v.casefold() in name for v in values):
                return False
        elif field == "publisherId":
            have = {urn_publisher(entry.get("identifier", ""))}
            by = entry.get("publisher")
            if isinstance(by, dict) and isinstance(by.get("identifier"), str):
                have.add(by["identifier"].lower())
            if not have.intersection(v.lower() for v in values):
                return False
        elif not key_matches(entry, FilterKey(field, "term"), values):
            return False
    return True


def parse_order(raw: Any) -> tuple[str, bool]:
    """``orderBy``: ``identifier`` (the default) or ``displayName``, optionally ``ASC``/``DESC``."""
    text = str(raw or "").strip()
    if not text:
        return "identifier", False
    parts = text.split()
    if len(parts) > 2 or parts[0] not in ("identifier", "displayName") or (
            len(parts) == 2 and parts[1].upper() not in ("ASC", "DESC")):
        raise ArdError(400, "orderBy must be identifier or displayName, optionally followed by ASC or DESC")
    return parts[0], len(parts) == 2 and parts[1].upper() == "DESC"


# --- pages ----------------------------------------------------------------------------

def parse_page(page_size: Any, page_token: Any, fingerprint: str, *,
               default: int = PAGE_SIZE_DEFAULT) -> tuple[int, int]:
    """``(size, offset)`` from ``pageSize`` and an opaque ``pageToken`` bound to the query."""
    if page_size is None or page_size == "":
        size = default
    else:
        try:
            size = int(page_size)
        except (TypeError, ValueError):
            raise ArdError(400, "pageSize must be an integer") from None
        if isinstance(page_size, bool) or not 0 <= size <= PAGE_SIZE_MAX:
            raise ArdError(400, f"pageSize must be an integer from 0 to {PAGE_SIZE_MAX}")
        # 0 is in the OpenAPI range (minimum 0) and asks for nothing in particular: the default page. Above the
        # OpenAPI maximum is refused rather than silently cut, so a client learns the limit instead of a short page.
        size = size or default
    if not page_token:
        return size, 0
    if not isinstance(page_token, str):
        raise ArdError(400, "pageToken must be a string")
    try:
        token = json.loads(b64url_decode(page_token))
        offset = int(token["o"])
        bound = str(token["q"])
    except Exception:  # noqa: BLE001
        raise ArdError(400, "pageToken is not one this registry issued") from None
    if bound != fingerprint or offset < 0:
        raise ArdError(400, "pageToken belongs to a different query")
    return size, offset


def page_token(offset: int, fingerprint: str) -> str:
    return b64url(json.dumps({"o": offset, "q": fingerprint}, separators=(",", ":")).encode())


def fingerprint(*parts: Any) -> str:
    """A short hash binding a page token to the query that produced it."""
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


# --- results --------------------------------------------------------------------------

def score(relevance: float) -> int:
    """The hub's search relevance (0..1) as ARD's informational 0..100 integer."""
    try:
        value = float(relevance)
    except (TypeError, ValueError):
        return 0
    return max(0, min(100, round(value * 100)))


def search_item(entry: dict[str, Any], *, score_value: int, source: str) -> dict[str, Any]:
    """A search result (§5.3.2): the entry itself, with ``score`` and ``source`` beside its terms.

    It keeps every term, ``version`` and ``trustManifests`` included, so a client can check the
    publisher's signature on the result it holds; only ``representativeQueries`` would be left
    out, as the spec suggests, and these entries carry none.
    """
    item = {k: v for k, v in entry.items() if k != "representativeQueries"}
    item["score"] = score_value
    item["source"] = source
    return item


def parse_facets(raw: Any) -> list[tuple[FilterKey, int, int]]:
    """``resultType.facets`` of an explore request (§5.3.3): ``(key, limit, minCount)``. A facet
    field takes the filter key syntax; this registry counts the listed terms and path keys."""
    if not isinstance(raw, dict):
        raise ArdError(400, "resultType must be an object with a facets array")
    facets = raw.get("facets")
    if not isinstance(facets, list) or not facets:
        raise ArdError(400, "resultType.facets must be a non-empty array")
    out: list[tuple[FilterKey, int, int]] = []
    for spec in facets:
        if not isinstance(spec, dict) or not isinstance(spec.get("field"), str):
            raise ArdError(400, "each facet needs a field")
        field = spec["field"]
        if not field.startswith("$") and field not in FACET_FIELDS:
            raise ArdError(400, f"unsupported facet field {field!r}; this registry counts "
                                f"{', '.join(FACET_FIELDS)} and JSONPath keys")
        key = parse_key(field)
        limit = spec.get("limit", FACET_LIMIT_DEFAULT)
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ArdError(400, f"facet {field!r} limit must be a positive integer")
        min_count = spec.get("minCount", 0)
        if isinstance(min_count, bool) or not isinstance(min_count, int) or min_count < 0:
            raise ArdError(400, f"facet {field!r} minCount must be a non-negative integer")
        out.append((key, min(limit, FACET_LIMIT_MAX), min_count))
    return out


def facet_counts(entries: list[dict[str, Any]], facets: list[tuple[FilterKey, int, int]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, limit, min_count in facets:
        counts: dict[str, int] = {}
        for entry in entries:
            values = [v if isinstance(v, str) else json.dumps(v) for v in key_values(entry, key)
                      if not isinstance(v, (dict, list))]
            for value in dict.fromkeys(values):
                if value:
                    counts[value] = counts.get(value, 0) + 1
        ranked = sorted(((v, c) for v, c in counts.items() if c >= min_count), key=lambda kv: (-kv[1], kv[0]))
        out[key.key] = {
            "buckets": [{"value": v, "count": c} for v, c in ranked[:limit]],
            "otherCount": sum(c for _, c in ranked[limit:]),
        }
    return out
