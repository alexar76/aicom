"""The ARD door (ARD 1.0): /.well-known/ard.json, /.well-known/did.json and the registry at /ard/v1.

See aimarket_hub/ard.py for the mapping and docs/ard.md for what a client sees. Every
route here is read-only and public; nothing in it moves money or changes the catalogue.
"""

from __future__ import annotations

import asyncio
import functools
import hashlib
import json
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from aimarket_hub import ai_catalog, aid_pka, ard
from aimarket_hub.access_policy import capability_access_mode
from aimarket_hub.catalog import catalogue_display_name
from aimarket_hub.config import HubConfig
from aimarket_hub.database import HubDatabase
from aimarket_hub.public_cache import PublicDocumentCache
from aimarket_hub.signing import Signer

_MANIFEST_MAX_AGE_S = 3600
_DESCRIPTOR_MAX_AGE_S = 300
_SIGNED_CACHE_MAX = 4096


class ArdLinkHeader:
    """Pure ASGI middleware: ``Link: <…/.well-known/ard.json>; rel="ard"`` on the root page.

    ARD 1.0 §5.1: a consumer honours ``rel="ard"`` and ``rel="ai-catalog"`` in an HTTP Link
    header (the AI Catalog door adds the second). Added to ``/`` only; the header costs
    nothing, but a Link on every response would be noise in every log.
    """

    def __init__(self, app: Any, *, link: str) -> None:
        self.app = app
        self.link = link.encode("latin-1")

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http" or scope.get("path") != "/" or scope.get("method") not in ("GET", "HEAD"):
            await self.app(scope, receive, send)
            return

        async def with_link(message: dict[str, Any]) -> None:
            if message["type"] == "http.response.start":
                message = {**message, "headers": [*(message.get("headers") or []), (b"link", self.link)]}
            await send(message)

        await self.app(scope, receive, with_link)


async def served_bytes(app: FastAPI, path: str) -> bytes | None:
    """The exact bytes ``app`` answers at ``path``, fetched through the app itself so a digest
    covers what a client receives, not a re-serialisation of it. None when the app does not
    answer 200 there. Shared by the ARD and AI Catalog doors."""
    import logging

    try:
        transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 0), raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://hub.internal", timeout=10) as client:
            response = await client.get(path)
        return response.content if response.status_code == 200 else None
    except Exception:  # noqa: BLE001 - a card that cannot be read is left out, not guessed
        logging.getLogger("aimarket_hub.api").warning("could not read %s for its digest", path, exc_info=True)
        return None


def register(
    *,
    app: FastAPI,
    config: HubConfig,
    db: HubDatabase,
    search: Callable[..., Awaitable[Any]],
    signer: Signer,
    wellknown_router: APIRouter,
) -> Callable[[], Awaitable[list[tuple[dict[str, Any], str]]]]:
    """Attach the ARD routes to ``wellknown_router`` and the root Link header to ``app``.

    Returns ``visible_entries``: every offer the hub's own search shows, as ``(ARD entry,
    publishing hub)`` in browse order. The AI Catalog door reads it, so both doors publish the
    same offers, descriptors and digests, and neither lists what the catalogue hides."""
    # api.py's module-level helpers; imported here because api.py imports this module.
    from aimarket_hub.api import _catalogue_snapshot

    base = config.hub_url.rstrip("/")
    did = ard.did_web(base)
    manifest_url = base + ard.WELL_KNOWN_PATH
    registry_url = base + ard.REGISTRY_PATH
    app.add_middleware(ArdLinkHeader, link=f'<{manifest_url}>; rel="ard"')
    # AID endpoint proof on /mcp, the endpoint the manifest's MCP entry leads to: a client that found
    # it through the domain's `_agent` record can check that this is the endpoint the domain named.
    aid_pka.install(app, signer=signer, hub_url=base)

    # The identity signatures are made under, as the AI Catalog door does: a root did:web without
    # a port (the signer profile takes no other), else the entries go unsigned.
    signing_did = "" if "%3A" in did else did

    def _now() -> str:
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    def _problem(error: ard.ArdError) -> JSONResponse:
        return JSONResponse(error.error(), status_code=error.status, media_type=ard.ERROR_MEDIA_TYPE,
                            headers={"Access-Control-Allow-Origin": "*"})

    def _sign(entry: dict[str, Any]) -> dict[str, Any]:
        """``entry`` with this hub's trust manifest (ARD 1.0 §4.5): contributor = the hub's
        did:web, which denotes the publisher domain of the entry's urn:air identifier."""
        if not signing_did:
            return entry
        return {**entry, "trustManifests": [
            ai_catalog.trust_manifest(entry, did=signing_did, issued_at=_now(), signature=signer.sign)]}

    # ── the well-known document ───────────────────────────────

    state: dict[str, Any] = {"manifest": None}
    manifest_lock = asyncio.Lock()

    async def _manifest() -> tuple[bytes, str] | None:
        """The well-known document: in ARD 1.0 it is an AI Catalog document, and a consumer
        reads both /.well-known/ai-catalog.json and /.well-known/ard.json (§5.1), so this hub
        serves the same bytes at both. Read once per process through the app itself; the AI
        Catalog door builds that document once per process too. A failure is not cached."""
        if state["manifest"] is not None:
            return state["manifest"]
        async with manifest_lock:
            if state["manifest"] is not None:
                return state["manifest"]
            body = await served_bytes(app, ai_catalog.WELL_KNOWN_PATH)
            if body is None:
                return None
            state["manifest"] = (body, '"' + hashlib.sha256(body).hexdigest() + '"')
            return state["manifest"]

    @wellknown_router.api_route(ard.WELL_KNOWN_PATH, methods=["GET", "HEAD"])
    async def ard_manifest(request: Request):
        """This hub's ARD well-known document (ARD 1.0 §5.1): its AI Catalog document."""
        built = await _manifest()
        if built is None:
            return _problem(ard.ArdError(500, "this hub could not build its catalogue document"))
        body, etag = built
        headers = {
            "Cache-Control": f"public, max-age={_MANIFEST_MAX_AGE_S}",
            "ETag": etag,
            "Access-Control-Allow-Origin": "*",
        }
        if request.headers.get("if-none-match", "").strip() == etag:
            return Response(status_code=304, headers=headers)
        return Response(content=body, media_type=ard.MANIFEST_MEDIA_TYPE, headers=headers)

    @wellknown_router.api_route(ard.DID_PATH, methods=["GET", "HEAD"])
    async def did_document():
        """The did:web document the trust manifests name as their contributor and signer."""
        if not did:
            return _problem(ard.ArdError(404, "this hub is not served at an https origin root, "
                                              "so it has no did:web identity"))
        return Response(
            content=ard.stable_bytes(ard.did_document(did, signer.public_key_b64, signer.pq_public_key_b64)),
            media_type=ard.DID_MEDIA_TYPE,
            headers={"Cache-Control": f"public, max-age={_MANIFEST_MAX_AGE_S}",
                     "Access-Control-Allow-Origin": "*"},
        )

    # ── the catalogue as ARD entries ──────────────────────────

    signed_cache: dict[tuple[str, str, str], dict[str, Any]] = {}
    peer_tags: dict[str, list[str]] = {}

    def _tags(source_hub: str) -> list[str]:
        """A federated row's tags: the categories its hub declares in its well-known."""
        if not source_hub or source_hub == "local":
            return []
        if source_hub not in peer_tags:
            try:
                peer = db.get_peer(source_hub)
            except Exception:  # noqa: BLE001 - a lookup must never fail a search
                peer = None
            declared = getattr(peer, "categories", None) or []
            peer_tags[source_hub] = sorted({str(c).strip().lower() for c in declared
                                            if isinstance(c, str) and str(c).strip()})[:20]
        return peer_tags[source_hub]

    def _signed(made: ard.CapabilityEntry) -> dict[str, Any]:
        """A local entry with this hub's trust manifest; signed once per (identifier, version, digest)."""
        if not made.local or not signing_did:
            return made.entry
        key = (made.entry["identifier"], made.entry.get("version", ""), made.entry["digest"])
        cached = signed_cache.get(key)
        if cached is None:
            if len(signed_cache) >= _SIGNED_CACHE_MAX:
                signed_cache.clear()
            cached = _sign(made.entry)
            signed_cache[key] = cached
        return cached

    # The sellable snapshot as ARD entries, rebuilt at most once per TTL: a catalogue walk is
    # 0.3-1 s on a crowded host, and these routes are public and unauthenticated. Built in a
    # worker thread; the builder never calls the cache (its lock is not re-entrant).
    entries_cache = PublicDocumentCache("AIMARKET_ARD_CACHE_S", 60.0)

    def _build_entries() -> dict[tuple[str, str, str], tuple[dict[str, Any], str]]:
        out: dict[tuple[str, str, str], tuple[dict[str, Any], str]] = {}
        for cap in _catalogue_snapshot(db, config):
            made = ard.capability_entry(cap, base, display_name=catalogue_display_name(cap),
                                        access_mode=capability_access_mode(cap), tags=_tags(cap.source_hub))
            out[(cap.product_id, cap.capability_id, cap.source_hub or "local")] = (_signed(made), made.source)
        return out

    async def _ranked(text: str) -> list[tuple[dict[str, Any], int, str]]:
        """``(entry, score, source)`` for every offer the hub's own search returns for
        ``text``, in its order. Empty text is the catalogue in browse order."""
        answer = await search(intent=text, limit=0)
        by_key = await run_in_threadpool(entries_cache.get, "entries", _build_entries)
        out: list[tuple[dict[str, Any], int, str]] = []
        for match in answer.get("matches", []):
            key = (match.get("product_id"), match.get("capability_id"), match.get("source_hub") or "local")
            found = by_key.get(key)
            if found is None:
                continue  # offered by search but not in the sellable snapshot: skipped, not guessed
            entry, source = found
            out.append((entry, ard.score(match.get("score") or 0.0) if text else 0, source))
        return out

    def guarded(handler: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
        """A registry route whose every failure answers with ARD's Error object: an ArdError as itself, anything
        else as 500 INTERNAL_ERROR (logged here), never the framework's own error body."""
        @functools.wraps(handler)
        async def run(*args: Any, **kwargs: Any) -> Any:
            try:
                return await handler(*args, **kwargs)
            except ard.ArdError as error:
                return _problem(error)
            except Exception:  # noqa: BLE001 - logged; the client gets the ARD error shape
                logging.getLogger("aimarket_hub.ard").exception("ARD registry request failed")
                return _problem(ard.ArdError(500, "the registry could not answer this request"))
        return run

    async def _json_body(request: Request) -> dict[str, Any]:
        try:
            body = json.loads(await request.body() or b"{}")
        except (ValueError, UnicodeDecodeError):
            raise ard.ArdError(400, "the request body is not JSON") from None
        if not isinstance(body, dict):
            raise ard.ArdError(400, "the request body must be a JSON object")
        return body

    @wellknown_router.get(ard.REGISTRY_PATH)
    async def ard_registry():
        """What this registry implements. Not defined by ARD; a client may ignore it."""
        return JSONResponse({
            "registry": base + ard.REGISTRY_PATH,
            "spec": ard.SPEC,
            "manifest": manifest_url,
            "endpoints": {
                "search": {"method": "POST", "url": base + ard.REGISTRY_PATH + "/search"},
                "explore": {"method": "POST", "url": base + ard.REGISTRY_PATH + "/explore"},
                "agents": {"method": "GET", "url": base + ard.REGISTRY_PATH + "/agents"},
            },
            "federation": {
                "supported": list(ard.FEDERATION_MODES),
                "note": (
                    "This hub copies the catalogues of the peers it admits (AIMarket federation), "
                    "so 'auto' and 'none' both answer from the local index, which already holds "
                    "the admitted peers' entries; no query is forwarded. 'referrals' adds no "
                    "referrals for now."
                ),
            },
            "filterKeys": {
                "terms": list(ard.TERM_KEYS),
                "derived": list(ard.DERIVED_KEYS),
                "paths": "JSONPath (RFC 9535) in the ARD Filter Path Profile: name and wildcard selectors, "
                         "e.g. $.trustManifests[*].contributor",
            },
            "facetFields": [*ard.FACET_FIELDS, "JSONPath keys as for filters"],
            "listFilter": {"fields": list(ard.LIST_FIELDS), "syntax": "field = 'a,b' AND field = 'c'",
                           "orderBy": "identifier | displayName [ASC|DESC]"},
            "score": "relevance of the hub's catalogue search (lexical and multilingual concepts), 0..100",
            "signing": {"contributor": signing_did or None, "profile": ai_catalog.PROFILE_EDDSA if signing_did else None,
                        "didDocument": base + ard.DID_PATH if signing_did else None},
            "protocol": "aimarket-v2",
        }, headers={"Access-Control-Allow-Origin": "*"})

    @wellknown_router.post(ard.REGISTRY_PATH + "/search")
    @guarded
    async def ard_search(request: Request):
        """POST /search (ARD 1.0 §5.3.2). Every identifier has one entry here, so the latest
        version of each is the one entry it has."""
        try:
            body = await _json_body(request)
            query = ard.parse_query(body.get("query"), text_required=True)
            federation = body.get("federation", "auto")
            if federation not in ard.FEDERATION_MODES:
                raise ard.ArdError(400, "federation must be one of auto, referrals, none")
            fp = ard.fingerprint("search", query.text, query.filter)
            size, offset = ard.parse_page(body.get("pageSize"), body.get("pageToken"), fp)
        except ard.ArdError as error:
            return _problem(error)
        ranked = [r for r in await _ranked(query.text) if ard.matches_filter(r[0], query.filter)]
        window = ranked[offset:offset + size]
        answer: dict[str, Any] = {
            # source is this registry's base URL (§5.3.2): the hub answers from its own index and forwards nothing.
            "results": [ard.search_item(e, score_value=s, source=registry_url) for e, s, _src in window],
        }
        if federation == "referrals":
            answer["referrals"] = []
        if offset + size < len(ranked):
            answer["pageToken"] = ard.page_token(offset + size, fp)
        return JSONResponse(answer, headers={"Access-Control-Allow-Origin": "*"})

    @wellknown_router.post(ard.REGISTRY_PATH + "/explore")
    @guarded
    async def ard_explore(request: Request):
        """POST /explore (§5.3.3): facet counts over the entries a query selects."""
        try:
            body = await _json_body(request)
            query = ard.parse_query(body.get("query"), text_required=False)
            facets = ard.parse_facets(body.get("resultType"))
        except ard.ArdError as error:
            return _problem(error)
        entries = [e for e, _s, _src in await _ranked(query.text) if ard.matches_filter(e, query.filter)]
        return JSONResponse({"resultType": "facets", "facets": ard.facet_counts(entries, facets)},
                            headers={"Access-Control-Allow-Origin": "*"})

    @wellknown_router.get(ard.REGISTRY_PATH + "/agents")
    @guarded
    async def ard_agents(request: Request):
        """GET /agents (§5.3.4): ``{items, total, pageToken}``. ``filter`` takes the Appendix A
        expression (``type = 'a,b' AND displayName = 'geo'``); a query parameter named like a
        term key (``type=…&tags=…``, repeated for OR) is also read, as before 3.24.0."""
        params = request.query_params
        try:
            raw_filter: dict[str, list[str]] = {}
            for name, value in params.multi_items():
                if name in ("pageSize", "pageToken", "filter", "orderBy"):
                    continue
                raw_filter.setdefault(name, []).append(value)
            flt = ard.parse_filter(raw_filter)
            clauses = ard.parse_list_filter(params.get("filter", ""))
            order, descending = ard.parse_order(params.get("orderBy"))
            fp = ard.fingerprint("agents", flt, clauses, order, descending)
            size, offset = ard.parse_page(params.get("pageSize"), params.get("pageToken"), fp,
                                          default=ard.LIST_PAGE_SIZE_DEFAULT)
        except ard.ArdError as error:
            return _problem(error)
        entries = [e for e, _s, _src in await _ranked("")
                   if ard.matches_filter(e, flt) and ard.matches_list_filter(e, clauses)]
        entries.sort(key=lambda e: (str(e.get(order) or "").casefold(), e["identifier"], e.get("version", "")),
                     reverse=descending)
        answer: dict[str, Any] = {"items": entries[offset:offset + size], "total": len(entries)}
        if offset + size < len(entries):
            answer["pageToken"] = ard.page_token(offset + size, fp)
        return JSONResponse(answer, headers={"Access-Control-Allow-Origin": "*"})

    @wellknown_router.api_route(ard.REGISTRY_PATH + "/capability", methods=["GET", "HEAD"])
    @guarded
    async def ard_capability(product_id: str = "", capability_id: str = "", source_hub: str = "local"):
        """The descriptor an entry's ``url`` names: the bytes its ``digest`` pins."""
        snapshot = await run_in_threadpool(_catalogue_snapshot, db, config)
        cap = next((c for c in snapshot if c.product_id == product_id and c.capability_id == capability_id
                    and (c.source_hub or "local") == (source_hub or "local")), None)
        if cap is None:
            return _problem(ard.ArdError(404, "no sellable capability with that product_id, "
                                              "capability_id and source_hub"))
        made = ard.capability_entry(cap, base, display_name=catalogue_display_name(cap),
                                    access_mode=capability_access_mode(cap), tags=[])
        return Response(
            content=made.descriptor,
            media_type=ard.CAPABILITY_TYPE,
            headers={"Cache-Control": f"public, max-age={_DESCRIPTOR_MAX_AGE_S}",
                     "ETag": '"' + made.entry["digest"].split(":", 1)[1] + '"',
                     "Access-Control-Allow-Origin": "*"},
        )

    allowed = {"": "GET", "/search": "POST", "/explore": "POST", "/agents": "GET", "/capability": "GET, HEAD"}

    @wellknown_router.api_route(ard.REGISTRY_PATH + "{rest:path}", include_in_schema=False,
                                methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
    async def ard_other(rest: str, request: Request):
        """Anything else under the registry: ARD's Error object, not the framework's (405 with Allow for a known
        path, 404 otherwise). Registered after the real routes, so it only sees what they do not take."""
        if rest in allowed:
            response = _problem(ard.ArdError(405, f"{request.method} is not allowed here; use {allowed[rest]}"))
            response.headers["Allow"] = allowed[rest]
            return response
        return _problem(ard.ArdError(404, "no such registry endpoint; see " + registry_url))

    async def visible_entries() -> list[tuple[dict[str, Any], str]]:
        return [(entry, source) for entry, _score, source in await _ranked("")]

    return visible_entries
