"""HTTP surface: the desk, the public API, the log, /check, badges, and the federation peer.

Everything here is read-only except three doors: ``/api/v1/check`` (rate-limited; writes a
digest count only when the caller opts in), the operator's ``/api/v1/admin/*`` (token), and
the hub's ``/ai-market/v2/invoke`` (the same read-only lookups as capabilities).
"""

from __future__ import annotations

import hmac
import ipaddress
import json
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from html import escape as html_escape
from typing import Any, Literal
from urllib.parse import quote
from xml.sax.saxutils import escape as xml_escape

import bleach
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from histor import (
    __version__,
    badge,
    card_compare,
    diffing,
    fingerprint_profiles,
    fingerprints,
    lineage_view,
    predecessor_reader,
    subregistry,
    toolcost,
    watch_paid,
)
from histor import instructions as instructions_mod
from histor import pages as pages_mod
from histor import signed_revisions as signed_revisions_mod
from histor.check import MAX_MATCHES, CheckError, other_revision_public
from histor.checkpoint import (
    COSIGNATURE_V1_TYPE,
    LOG_KEY_TYPE,
    NoteError,
    parse_signature_line,
    sign_checkpoint,
    vkey,
)
from histor.declared import public as declared_public
from histor.delivery_links import DeliveryLinks
from histor.extras import scheme_for_digest
from histor.journey import EVENTS as JOURNEY_EVENTS
from histor.journey import SOURCES as JOURNEY_SOURCES
from histor.labels import CONTINUITY, OBSERVATION, SHORT
from histor.lookalike import default_index
from histor.packages import package_key
from histor.receipts import AnchorRefused
from histor.server_page_text import APPROVAL_GLOBAL_TEXT, CARD_TEXT, WATCH_TEXT
from histor.service import Services, crawl_in_background, scheduler
from histor.tiles import TileError, TileIntegrityError, parse_tile_path, read_tile
from histor.untrusted import TooDeep, loads_cut, loads_limited
from histor.witness_api import read_bounded_body, witness_router

# Prerender cards are intentional HTML; bleach.clean is the sanitizer CodeQL py/reflective-xss models.
_VIEW_TAGS = frozenset({
    "div", "h2", "h3", "p", "a", "ul", "li", "time", "dl", "dt", "dd",
    "code", "strong", "article", "span",
})
_VIEW_ATTRS = {
    "a": ["href", "class", "data-journey", "type"],
    "div": ["class", "id", "aria-live"],
    "h2": ["class"], "h3": ["class"], "p": ["class"],
    "ul": ["class"], "li": [], "time": ["class", "datetime"],
    "dl": ["class"], "dt": ["class"], "dd": ["class"],
    "code": [], "strong": [], "article": ["class", "id"], "span": ["class"],
}


def _safe_view_html(fragment: str) -> str:
    """Allowlist-clean prerender HTML before it enters the desk shell (CodeQL py/reflective-xss)."""
    return bleach.clean(
        fragment,
        tags=_VIEW_TAGS,
        attributes=_VIEW_ATTRS,
        protocols={"http", "https", "mailto"},
        strip=True,
    )


def _client_detail(exc: BaseException) -> str:
    """HTTP detail for histor domain refusals (author-written client messages).

    Only the exception types histor raises with intentional API copy. Library
    ValueError and unexpected Exception stay ``request refused`` so stack-ish
    text is not reflected (CodeQL py/stack-trace-exposure).
    """
    if isinstance(exc, (
        CheckError,
        TileError,
        TileIntegrityError,
        TooDeep,
        AnchorRefused,
        watch_paid.WatchError,
        watch_paid.Unavailable,
        watch_paid.Refused,
    )):
        detail = exc.args[0] if exc.args else ""
        if isinstance(detail, str) and detail:
            return detail
    return "request refused"


def _public_run_error(error: str | None) -> str | None:
    """Keep the monitoring signal while leaving exception details in the operator's logs and store."""
    if not error:
        return None
    return "interrupted" if error.startswith("interrupted:") else "failed"


#: Largest id the store can be asked for: SQLite and Postgres both keep ids in a signed 64-bit
#: integer, and a bigger value in a query parameter overflowed the SQLite driver (a 500).
_ID_MAX = 2**63 - 1

PRODUCT_ID = "histor"
#: How often server cards differ from what their servers serve, and where the card lives (2026-11-28).
CARD_STUDY = "https://modelmarket.dev/blog/more-than-one-in-three-mcp-server-cards-disagrees-with-its-own-server/"
MAX_CHECK_BYTES = 2 * 1024 * 1024


SPA_ROUTES = ("/", "/servers", "/changes", "/log", "/check", "/about", "/stats", "/watch")
# Titles and descriptions already written in the desk shell (nav, i18n.js, footer).
# Each route keeps one document; nothing here is a page per change type or per server.
DESK_ROUTE_META = {
    "/servers": (
        "Servers · HISTOR",
        "The index lists remote endpoints and packages tracked by HISTOR, including curated entries. "
        "“Observed” means HISTOR recorded the entry’s tool definitions.",
    ),
    "/changes": (
        "Tool-definition changes · HISTOR",
        "Tool-definition changes HISTOR observed, newest first. A change is a date and a diff, not an accusation.",
    ),
    "/log": (
        "Log · HISTOR",
        "The log is an RFC 9162 Merkle tree over every label ever issued. A signed tree head commits to its "
        "size and root; a consistency proof shows a later head extends an earlier one.",
    ),
    "/check": (
        "Check your tool set · HISTOR",
        "Paste the tools your client received from a server. HISTOR compares their MTL/1 digest with what it "
        "observed at that endpoint and answers, signed. Nothing but the digest is stored, and only if you tick the box.",
    ),
    "/about": (
        "ἵστωρ — the one who knows because they saw · HISTOR",
        "A public, append-only record of what MCP servers advertised, and when it changed.",
    ),
    "/stats": (
        "State of MCP · HISTOR",
        "Registry figures are from the last completed crawl. The current index includes remote endpoints and packages.",
    ),
}
MONGODB_GUIDE = "/mongodb-mcp-read-only-tools.html"
VC_MEDIA = "application/vc"
# A proof whose path crosses a tree node the log does not hold. On 2026-12-08 a host move lost the nodes under
# positions 4,418,706-4,419,347; the tree above them is whole (the witnesses cosign it), but an inclusion proof for
# the 146 labels beside them, or a consistency proof from a size inside that range, cannot be built. Answering 500
# told a client nothing; 410 says it will not come back.
LOST_NODE = "this proof needs a tree node the log no longer holds"

CAPS = (
    # Order matters to a Hub's admission assay, which probes the first free capabilities with an
    # input built from their schemas: `changes` answers any input, so it goes first.
    {
        "capability_id": "histor.changes@v1",
        "representative_queries": [
            "recent changes to MCP server tools",
            "which MCP servers changed their tools today",
            "new outside addresses in MCP tool descriptions",
        ],
        "name": "Recent MCP tool-definition changes",
        "description": (
            "The newest tool-definition changes HISTOR observed at remote MCP endpoints in the official registry: "
            "which tools were added, removed or modified, any outside address (host, e-mail, IP) that newly appeared "
            "(link shorteners among them listed apart), and a link to each full diff."
        ),
        "price_per_call_usd": 0.0,
        "input_schema": {"type": "object", "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 50}}},
    },
    {
        "capability_id": "histor.check@v1",
        "representative_queries": [
            "was this MCP tool list seen before",
            "check an MCP server's tools against the transparency log",
            "has this tool set changed since I approved it",
        ],
        "name": "Check an MCP tool set against the log",
        "description": (
            "Send an MCP endpoint (or registry name) and the tools/list you received, or its MTL/1 digest. "
            "Returns, signed: whether HISTOR observed the same set there, since when, earlier sets, the "
            "WARDEN pattern matches for it, and the stored advisory classifier verdict if HISTOR has one "
            "(any language; one model's opinion, not a log label). Says what was advertised, never that a "
            "server is safe."
        ),
        "price_per_call_usd": 0.0,
        "input_schema": {
            "type": "object",
            "properties": {
                "endpoint": {"type": "string", "description": "the MCP endpoint URL"},
                "name": {"type": "string", "description": "or the server's registry name"},
                "tools": {"type": "array", "description": "the tools array of the tools/list result you received"},
                "toolSetDigest": {"type": "string", "description": "or its MTL/1 tool-set digest (sha256-…)"},
                "contribute": {"type": "boolean", "description": "add (endpoint, digest, day) to a public count"},
            },
        },
    },
    {
        "capability_id": "histor.server@v1",
        "representative_queries": [
            "observation record of an MCP server",
            "when did this MCP server last change",
            "tool count and history of an MCP endpoint",
        ],
        "name": "MCP server observation record",
        "description": (
            "HISTOR's observation record for one MCP endpoint (or every endpoint of a registry name): tool-set "
            "digest, tool count, first pinned, last observed, unchanged since, change count and last status, "
            "with links to the full record and its labels."
        ),
        "price_per_call_usd": 0.0,
        "input_schema": {"type": "object", "properties": {"endpoint": {"type": "string"}, "name": {"type": "string"}}},
    },
)


def _ago(days: int) -> str:
    return (datetime.now(UTC) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


# The desk's INVISIBLE pattern (desk.js): shown as ⟨U+…⟩ so a hidden character stays visible.
_INVISIBLE = re.compile("[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f­͏؜ᅟᅠ឴឵"
                        "᠋-᠏​-‏‪-‮⁠-⁯ㅤ︀-️﻿ﾠ￰-￻"
                        "\U000e0000-\U000e007f]")
PRERENDER_TOOLS = 100
PRERENDER_CHARS = 400
WATCH_SAMPLE = "236eb5f0481cc99c"
WATCH_CONTACT = "mailto:qwezzy721@gmail.com?subject=HISTOR%20Watch%20team%20pilot"
APPROVAL_FILTER = "approval_relaxing=true"
APPROVAL_CHANGES_PATH = f"/changes?{APPROVAL_FILTER}"
APPROVAL_FEED_PATH = f"/feed.xml?{APPROVAL_FILTER}"
APPROVAL_PAGE_SIZE = 60


def _shown(text: Any, limit: int = PRERENDER_CHARS) -> str:
    """Publisher text as escaped HTML: invisible characters named, cut at ``limit``."""
    s = str(text or "")
    s = s if len(s) <= limit else s[:limit].rstrip() + " …"
    # html.escape is the sanitizer CodeQL py/reflective-xss recognizes.
    return html_escape(_INVISIBLE.sub(lambda m: f"⟨U+{ord(m.group()):04X}⟩", s), quote=True)


def _approval_transitions(change: dict[str, Any], limit: int) -> list[str]:
    tools = list(change["summary"]["tools"].items())
    return [
        f"{name}: " + ", ".join(f"{hint} {str(before).lower()} → {str(after).lower()}"
                               for hint, (before, after) in tool["annotations"].items())
        for name, tool in tools[:limit]
    ]


def _approval_event_path(target_id: str, event_id: int, *, lang: str = "en", exact: bool = True) -> str:
    event_query = f"&event={event_id}" if exact else ""
    lang_query = "" if lang == "en" else f"&lang={lang}"
    return f"/s/{target_id}?{APPROVAL_FILTER}{event_query}{lang_query}#approval-change-{event_id}"


def _approval_card(change: dict[str, Any], lang: str, *, global_view: bool = False) -> str:
    event_id = change["id"]
    observed = _shown(change["observedAt"])
    out = [f'<article class="tool approval-change" id="approval-change-{event_id}">']
    if global_view:
        href = xml_escape(_approval_event_path(change["targetId"], event_id, lang=lang))
        name = _shown(change["targetTitle"] or change["targetName"], 200)
        out.append(f'<h3 class="tn"><a href="{href}">{name}</a></h3>')
    out.append(f'<time class="mono muted" datetime="{observed}">{observed}</time><ul>')
    out.extend(f'<li>{_shown(text)}</li>' for text in _approval_transitions(change, PRERENDER_TOOLS))
    more = change["summary"]["changedTools"] - PRERENDER_TOOLS
    if more > 0:
        out.append(f'<li>{CARD_TEXT[lang]["more"].format(count=more)}</li>')
    out.append('</ul></article>')
    return "".join(out)


def _approval_global_prerender(changes: list[dict[str, Any]], lang: str, cursor: int | None) -> str:
    copy = CARD_TEXT[lang]
    atom, definitions, more = APPROVAL_GLOBAL_TEXT[lang]
    lang_suffix = "" if lang == "en" else f"?lang={lang}"
    out = [
        f'<div class="detail desk-entry"><h2 class="desk-heading">{copy["approval_filter"]}</h2>',
        f'<p class="muted">{copy["approval_note"]}</p>',
        f'<div class="cta"><a class="btn btn-primary" data-journey="watch_feed_clicked" '
        f'type="application/atom+xml" href="{APPROVAL_FEED_PATH}">{atom}</a>',
        f'<a class="btn btn-ghost" href="/changes{lang_suffix}">{definitions}</a></div>',
    ]
    out.extend(_approval_card(change, lang, global_view=True) for change in changes)
    if not changes:
        out.append(f'<p class="empty">{copy["approval_none"]}</p>')
    if cursor is not None:
        lang_query = "" if lang == "en" else f"&amp;lang={lang}"
        out.append(f'<a class="btn btn-ghost" href="{APPROVAL_CHANGES_PATH}&amp;before={cursor}{lang_query}">{more}</a>')
    out.append('</div>')
    return "".join(out)


def _approval_prerender(t: dict[str, Any], lang: str, changes: list[dict[str, Any]]) -> str:
    copy = CARD_TEXT[lang]
    target_id = t["id"]
    lang_query = "" if lang == "en" else f"?lang={lang}"
    out = [
        f'<div class="detail desk-entry"><h2 class="desk-heading">{_shown(t["title"] or t["name"], 200)}</h2>',
        f'<p class="mono muted">{_shown(t["name"], 200)} · {_shown(t["endpoint"], 300)}</p>',
        f'<h3 class="block-h">{copy["approval_filter"]}</h3><p class="muted">{copy["approval_note"]}</p>',
        f'<div class="cta"><a class="btn btn-primary" data-journey="watch_feed_clicked" '
        f'href="/feed.xml?watch={target_id}&amp;{APPROVAL_FILTER}">{copy["approval_atom"]}</a>',
        f'<a class="btn btn-ghost" href="/s/{target_id}{lang_query}">{copy["approval_back"]}</a></div>',
    ]
    out.extend(_approval_card(change, lang) for change in changes)
    if not changes:
        out.append(f'<p class="empty">{copy["approval_none"]}</p>')
    out.append('</div>')
    return "".join(out)


def _server_summary(t: dict[str, Any], copy: dict[str, Any]) -> str:
    """The facts a search result can show for one server: how many tools, how many recorded changes,
    since when. Empty until HISTOR has a tool set for it (then the page has nothing to summarize)."""
    if t.get("current_count") is None or not t.get("last_ok") or not t.get("first_pinned"):
        return ""
    def day(value: Any) -> str:
        return str(value or "")[:10]

    tools, changes = int(t["current_count"]), int(t.get("changes") or 0)
    return copy["summary"].format(
        tools=f"{tools} tool{'' if tools == 1 else 's'}", tools_n=tools,
        changes=f"{changes} change{'' if changes == 1 else 's'}", changes_n=changes,
        last=day(t["last_ok"]), first=day(t["first_pinned"]),
        since=day(t.get("unchanged_since") or t["first_pinned"]),
    )


def _server_prerender(t: dict[str, Any], tools_json: str | None, lang: str, change: dict[str, Any] | None) -> str:
    """What the desk shows for one server, as plain HTML inside #view.

    Without it all /s/<id> pages were the landing page with another <title> — 99.7% the same
    text — and search engines indexed three of 39k. desk.js replaces #view on load, so a
    browser with scripts sees the desk as before; crawlers and readers without scripts get the
    record. Facts only, the publisher's text escaped: HISTOR never calls a server safe.
    """
    name = t["title"] or t["name"]
    day = lambda v: str(v)[:10] if v else "—"  # noqa: E731
    copy = CARD_TEXT[lang]
    values = (day(t["first_pinned"]), day(t["unchanged_since"]), day(t["last_ok"]),
              t["ok_observations"], t["changes"], "—" if t["current_count"] is None else t["current_count"])
    facts = zip(copy["facts"], values, strict=True)
    out = [f'<div class="detail"><div class="desk-entry"><h2 class="desk-heading">{_shown(name, 200)}</h2>',
           f'<p class="mono muted">{_shown(t["name"], 200)} · {_shown(t["endpoint"], 300)}</p>']
    target_id = t["id"]
    if change:
        out.append(f'<p><strong>{copy["latest"]}</strong> · {_shown(change["observed_at"])}</p>')
    out.append('<div class="cta">')
    out.append(f'<a class="btn btn-primary" data-journey="watch_feed_clicked" href="/feed.xml?watch={target_id}">'
               f'{copy["follow"]}</a>')
    out.append(f'<a class="btn btn-ghost" href="/s/{target_id}?{APPROVAL_FILTER}&amp;lang={lang}">'
               f'{copy["approval_filter"]}</a>')
    if t["current_toolset"]:
        out.append(f'<a class="btn btn-ghost" href="/check?sample={target_id}&amp;lang={lang}">{copy["check"]}</a>')
    if change:
        out.append(f'<a class="btn btn-ghost" href="/api/v1/changes/{change["id"]}">{copy["diff"]}</a>')
    proof_label = change.get("label_id") if change else t["chain_label"]
    if proof_label:
        out.append(f'<a class="btn btn-ghost" href="/api/v1/labels/{quote(proof_label, safe="")}/proof">{copy["proof"]}</a>')
    out.append('</div></div>')
    if t["description"]:
        out.append(f'<p class="muted">{_shown(t["description"])}</p>')
    out.append('<dl class="facts">' + "".join(f"<div class=\"fact\"><dt class=\"k\">{k}</dt><dd class=\"v\">{_shown(v)}</dd></div>"
                                             for k, v in facts) + "</dl>")
    try:
        tools = json.loads(tools_json) if tools_json else []
    except ValueError:
        tools = []
    tools = [x for x in tools if isinstance(x, dict)] if isinstance(tools, list) else []
    if tools:
        heading = copy["definitions"].format(count=len(tools))
        out.append(f'<h3 class="block-h">{heading}</h3><ul class="prerender-tools">')
        out += [f"<li><code>{_shown(x.get('name'), 120)}</code> — {_shown(x.get('description'))}</li>" for x in tools[:PRERENDER_TOOLS]]
        if len(tools) > PRERENDER_TOOLS:
            out.append("<li>" + copy["more"].format(count=len(tools) - PRERENDER_TOOLS) + "</li>")
        out.append("</ul>")
    details = copy["details"].format(api=f'<code>/api/v1/servers/{t["id"]}</code>')
    out.append(f'<p class="faint">{details}</p>')
    namespace = pages_mod.namespace_of(str(t["name"]))
    if "/" in str(t["name"]) and pages_mod.NAMESPACE.fullmatch(namespace):
        # The publisher's other servers: a link a crawler can follow from every server page.
        out.append(f'<p class="faint"><a href="/p/{_shown(namespace, 200)}">{_shown(namespace, 200)}</a></p>')
    out.append("</div>")
    return "".join(out)


class RateLimiter:
    """Sliding window per key. In memory: one instance serves the site, so that is enough.

    Memory is bounded for real: once more than ``max_keys`` keys exist, keys whose newest hit is
    older than the longest window are dropped — at most once a minute, so a spray of addresses
    costs one sweep per minute rather than one per request.
    """

    def __init__(self, max_keys: int = 50000, longest_window_s: float = 86400) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self.max_keys = max_keys
        self.longest_window_s = longest_window_s
        self._swept = 0.0

    def allow(self, key: str, limit: int, window_s: float) -> bool:
        now = time.monotonic()
        with self._lock:
            if len(self._hits) > self.max_keys and now - self._swept > 60:
                self._swept = now
                stale = [k for k, v in self._hits.items() if not v or now - v[-1] > self.longest_window_s]
                for k in stale:
                    del self._hits[k]
            hits = self._hits[key]
            while hits and now - hits[0] > window_s:
                hits.popleft()
            if len(hits) >= limit:
                return False
            hits.append(now)
            return True


def _xml_text(value: Any) -> str:
    """Escaped, and stripped of the characters XML 1.0 cannot carry at all (a tool name may hold them)."""
    text = "".join(ch for ch in str(value) if ch in "\t\n\r" or ("\x20" <= ch <= "\ud7ff")
                   or ("\ue000" <= ch <= "\ufffd") or ch >= "\U00010000")
    return xml_escape(text)



def _json_or_none(text: str | None) -> Any:
    try:
        return json.loads(text) if text else None
    except ValueError:
        return None

def _with_agreement(declaration_file: dict[str, Any] | None, target: dict[str, Any], extras_scheme: str | None) -> dict[str, Any] | None:
    """A signed statement's two digests next to the ones HISTOR recorded for the server now
    (histor.signed_declaration): ``agreesWithObserved`` says, per digest, whether they are the same.
    The extras digest is compared only when HISTOR writes it in the RFC 8785 form the statement uses;
    a stated ``null`` means no tool has an extra member, which HISTOR records as ``""``."""
    stated = ((declaration_file or {}).get("statement") or {}).get("inForce", {}).get("toolSetDigest")
    if not declaration_file or not stated or not target.get("current_toolset"):
        return declaration_file
    observed_extras = target.get("current_extras")
    if observed_extras == "":
        extras: bool | None = stated.get("extras") is None
    elif observed_extras is None or extras_scheme != "rfc8785":
        extras = None
    else:
        extras = stated.get("extras") == observed_extras
    return {**declaration_file, "agreesWithObserved": {
        "contract": stated.get("contract") == target["current_toolset"], "extras": extras,
        "observed": target.get("last_ok")}}


def _timeline_runs(history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Observations (newest first, as the store gives them) as runs of the same outcome, oldest first."""
    runs: list[dict[str, Any]] = []
    for h in reversed(history):
        key = (h["status"], h["toolset"], h["subject"], h.get("package_version"), h.get("launch"), h.get("protocol"),
               h["server_version"], h.get("registry_version"), h.get("instructions"))
        if runs and runs[-1]["key"] == key:
            runs[-1]["until"] = h["observed_at"]
            runs[-1]["count"] += 1
        else:
            runs.append({"key": key, "from": h["observed_at"], "until": h["observed_at"], "count": 1,
                         "status": h["status"], "detail": h["detail"], "toolSetDigest": h["toolset"],
                         "subjectDigest": h["subject"], "toolCount": h["tool_count"],
                         "serverName": h["server_name"], "serverVersion": h["server_version"],
                         "packageVersion": h.get("package_version"),
                         "registryVersion": h.get("registry_version"),
                         "protocolVersion": h.get("protocol") or None,
                         # NULL not read (older rows, failures), "" none sent, else the text's digest.
                         "instructionsDigest": h.get("instructions"),
                         "launch": _json_or_none(h.get("launch"))})
    for r in runs:
        r.pop("key")
    return runs


def create_app(services: Services) -> FastAPI:
    settings = services.settings
    store = services.store
    delivery_links = services.delivery_links or DeliveryLinks()
    # c2sp.org/tlog-tiles (histor.tiles) under the checkpoint origin's path, where a witness that found the
    # log in a witness-network list looks for it: https://<origin>/checkpoint and https://<origin>/tile/...
    # The path follows the origin, not the public base: log v2 (logs.modelmarket.dev/log/v2) serves /log/v2/ whether its
    # pages are published at logs.modelmarket.dev or at histor.modelmarket.dev.
    tiles_path = settings.log_path
    limiter = RateLimiter()
    proxies = []
    for entry in settings.trusted_proxies:
        try:
            proxies.append(ipaddress.ip_network(entry, strict=False))
        except ValueError:
            continue

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        thread = threading.Thread(target=scheduler, args=(services,), name="histor-scheduler", daemon=True)
        thread.start()
        threading.Thread(target=watch_paid.worker, args=(services,), name="histor-watch", daemon=True).start()
        if services.delivery_links is not None:
            threading.Thread(target=delivery_links.worker, args=(services.stop,), name="histor-delivery",
                             daemon=True).start()
        yield
        services.stop.set()

    # No Swagger page: it loads its script from a CDN with inline boot code, which the production
    # CSP (script-src 'self') rightly blocks — it rendered blank. The schema itself is served.
    app = FastAPI(title="HISTOR", version=__version__, docs_url=None, redoc_url=None,
                  openapi_url="/api/openapi.json", lifespan=lifespan)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        path = request.url.path
        if path.startswith("/assets/"):
            # Page code must revalidate (a 304 is cheap) or a returning visitor keeps running last
            # week's desk against this week's API; fonts and the pinned three.js never change.
            immutable = path.startswith(("/assets/fonts/", "/assets/vendor/"))
            response.headers["Cache-Control"] = "public, max-age=604800" if immutable else "no-cache"
        if path.startswith(("/api/", "/badge/")):
            # Data, not pages: a crawler may read it (the desk renders from it) but should not list it.
            response.headers.setdefault("X-Robots-Tag", "noindex")
        if path.startswith(("/api/v1/admin/", "/api/v1/watch/")):
            # Watch can return a bearer token, webhook secret or checkout URL. The operator
            # authenticates with a custom header that shared caches do not recognize.
            response.headers["Cache-Control"] = "no-store"
        elif path.startswith(("/api/", "/badge/", "/.well-known/", "/ai-market/", "/feed.xml")) and not path.startswith("/api/v1/journey/"):
            # Public, unauthenticated, read-only data: any origin may read it (the GitHub Pages
            # landing reads the live counters from here). Watch and browser events stay same-origin:
            # Watch has a private subscription token and event attribution is local to this desk.
            response.headers.setdefault("Access-Control-Allow-Origin", "*")
        return response

    @app.options("/api/v1/check")
    @app.options("/ai-market/v2/invoke")
    def preflight() -> Response:
        # A JSON POST from another origin (the GitHub Pages desk) is preceded by this. No
        # credentials are ever accepted, so the wildcard origin is safe.
        return Response(status_code=204, headers={
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Max-Age": "86400",
        })

    def client_ip(request: Request) -> str:
        peer = request.client.host if request.client else ""
        try:
            peer_ip = ipaddress.ip_address(peer)
        except ValueError:
            return peer or "unknown"
        if any(peer_ip in net for net in proxies):
            forwarded = request.headers.get("x-forwarded-for", "")
            if forwarded:
                return forwarded.split(",")[-1].strip() or peer
            real = request.headers.get("x-real-ip", "").strip()
            if real:
                return real
        return peer

    @app.post("/api/v1/journey/{source}/{event}", status_code=204, include_in_schema=False)
    async def desk_journey(source: str, event: str, request: Request) -> Response:
        """The access log counts accepted events. No payload, cookie, or event store."""
        if (source not in JOURNEY_SOURCES or event not in JOURNEY_EVENTS or request.url.query
                or request.headers.get("dnt") == "1" or request.headers.get("sec-gpc") == "1"):
            return Response(status_code=404)
        if (request.headers.get("origin") != settings.public_base
                or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"):
            return Response(status_code=403)
        if not limiter.allow(f"journey:{client_ip(request)}", 60, 60):
            return Response(status_code=429)
        if await read_bounded_body(request, 1):
            return Response(status_code=400)
        return Response(status_code=204, headers={"Cache-Control": "no-store"})

    def last_crawl_error() -> str | None:
        """The newest crawl's error, from memory or — after a restart — from the runs table.

        In memory only, a failed crawl vanished from /health on the next restart, and a monitor
        polling /health never saw it (audit F24).
        """
        if services.last_error:
            return _public_run_error(services.last_error)
        last = store.last_run(finished_only=True)
        return _public_run_error(last["stats"].get("error")) if last else None

    def operator(request: Request) -> None:
        token = settings.operator_token
        given = request.headers.get("x-histor-operator", "")
        if not token:
            raise HTTPException(status_code=503, detail="operator token not configured")
        if not hmac.compare_digest(given.encode(), token.encode()):
            raise HTTPException(status_code=401, detail="operator token required")

    # -- desk -----------------------------------------------------------------------

    index_file = settings.landing_dir / "index.html"

    def _stamp_route_meta(html: str, *, title: str, description: str, canonical: str) -> str:
        """Give one desk route its own title, description and canonical. Copy is constant."""
        quote = {'"': "&quot;"}
        safe_title = xml_escape(title)
        safe_desc = xml_escape(description, quote)
        safe_url = xml_escape(canonical)
        html = re.sub(r"<title>.*?</title>", lambda _: f"<title>{safe_title}</title>", html, count=1, flags=re.S)
        html = re.sub(
            r'<meta name="description" content="[^"]*"/>',
            f'<meta name="description" content="{safe_desc}"/>',
            html, count=1,
        )
        html = re.sub(
            r'<link rel="canonical" href="[^"]*"/>',
            f'<link rel="canonical" href="{safe_url}"/>',
            html, count=1,
        )
        for key, value in (("og:title", safe_title), ("og:description", safe_desc), ("og:url", safe_url)):
            html = re.sub(
                rf'<meta property="{key}" content="[^"]*"/>',
                f'<meta property="{key}" content="{value}"/>',
                html, count=1,
            )
        return html

    def _desk_shell(request: Request, *, desk_first: bool = False) -> Response:
        """The desk. One file serves both the service and GitHub Pages: relative asset paths
        work under /histor/ on Pages, and here a <base href="/"> makes them resolve from /s/<id>."""
        if not index_file.is_file():
            raise HTTPException(status_code=404, detail="landing missing")
        page = index_file.read_text(encoding="utf-8").replace("<!--HISTOR:BASE-->", '<base href="/">', 1)
        path = request.url.path
        if desk_first or path in ("/watch", "/check") or path.startswith("/s/"):
            before, start, rest = page.partition("<!--HISTOR:DESK-START-->")
            desk, end, after = rest.partition("<!--HISTOR:DESK-END-->")
            if start and end:
                page = (before + after).replace("<!--HISTOR:DESK-FIRST-->", desk, 1)
        if path == "/watch":
            raw_lang = request.query_params.get("lang", "en")
            # Only string literals reach href / lang= (Semgrep raw-html-format + CodeQL XSS).
            if raw_lang == "ru":
                lang = "ru"
            elif raw_lang == "es":
                lang = "es"
            elif raw_lang == "fr":
                lang = "fr"
            elif raw_lang == "zh":
                lang = "zh"
            else:
                lang = "en"
            title, lead, pilot, sample = WATCH_TEXT[lang]
            sample_href = f"/s/{WATCH_SAMPLE}" if lang == "en" else f"/s/{WATCH_SAMPLE}?lang={lang}"
            card = (
                '<div class="desk-entry"><h2 class="desk-heading">' + title + "</h2><p>" + lead + "</p>"
                '<div class="cta"><a class="btn btn-primary" data-journey="pilot_contact_clicked" '
                'href="' + WATCH_CONTACT + '">' + pilot + "</a>"
                '<a class="btn btn-ghost" href="' + sample_href + '">' + sample + "</a></div></div>"
            )
            page = page.replace('<html lang="en">', '<html lang="' + lang + '">', 1)
            # vx-ok: WATCH_TEXT copy is constant; lang is a string literal; bleach.clean allowlists tags.
            page = page.replace(
                '<div id="view" aria-live="polite"></div>',
                '<div id="view" aria-live="polite">' + _safe_view_html(card) + "</div>",
                1,
            )
            page = _stamp_route_meta(
                page, title=title, description=lead, canonical=settings.public_base + path,
            )
        elif path in DESK_ROUTE_META:
            route_title, route_desc = DESK_ROUTE_META[path]
            page = _stamp_route_meta(
                page, title=route_title, description=route_desc, canonical=settings.public_base + path,
            )
        return Response(page, media_type="text/html; charset=utf-8", headers={"Cache-Control": "no-cache"})

    def spa(request: Request) -> Response:
        return _desk_shell(request)

    def _approval_page(limit: int, before: int | None, watch: str | None = None) -> tuple[list[dict[str, Any]], int | None]:
        rows = store.approval_relaxing_changes(limit=limit + 1, before_id=before, target_id=watch)
        return rows[:limit], rows[limit - 1]["id"] if len(rows) > limit else None

    def _approval_record(target_id: str, event: int | None) -> list[dict[str, Any]]:
        if event is None:
            return store.extras_changes(target_id, approval_relaxing=True)
        row = store.approval_relaxing_change(target_id, event)
        if row is None:
            raise HTTPException(status_code=404, detail="unknown confirmation hint change")
        return [row]

    def _approval_atom_discovery(html: str, feed_path: str) -> str:
        feed_url = xml_escape(settings.public_base + feed_path)
        return re.sub(r'<link rel="alternate" type="application/atom\+xml"[^>]*/>',
                      lambda _: f'<link rel="alternate" type="application/atom+xml" href="{feed_url}"/>',
                      html, count=1)

    for route in SPA_ROUTES:
        # HEAD too: link checkers and card fetchers probe with HEAD, and 405 reads as "down".
        if route != "/changes":
            app.add_api_route(route, spa, methods=["GET", "HEAD"], include_in_schema=False)

    @app.api_route("/changes", methods=["GET", "HEAD"], include_in_schema=False)
    def changes_page(request: Request, lang: str = "en", approval_relaxing: bool = False,
                     before: int | None = Query(None, ge=1, le=_ID_MAX)) -> Response:
        lang = lang if lang in CARD_TEXT else "en"
        label = CARD_TEXT[lang]["approval_filter"]
        page = _desk_shell(request, desk_first=approval_relaxing).body.decode("utf-8")
        page = page.replace('<html lang="en">', f'<html lang="{xml_escape(lang)}">', 1)
        lang_query = "" if lang == "en" else f"&amp;lang={lang}"
        record = f'<a class="btn btn-ghost" href="{APPROVAL_CHANGES_PATH}{lang_query}">{label}</a>'
        if approval_relaxing:
            rows, cursor = _approval_page(APPROVAL_PAGE_SIZE, before)
            record = _approval_global_prerender(rows, lang, cursor)
            page = _approval_atom_discovery(page, APPROVAL_FEED_PATH)
            page = re.sub(r"<title>.*?</title>", lambda _: f"<title>{xml_escape(label)} · HISTOR</title>",
                          page, count=1, flags=re.S)
            base_url = settings.public_base + APPROVAL_CHANGES_PATH
            alternates = {code: base_url if code == "en" else f"{base_url}&lang={code}" for code in CARD_TEXT}
            alternates["x-default"] = base_url
            page = re.sub(r'<link rel="alternate" hreflang="([^"]+)" href="[^"]*"/>',
                          lambda m: f'<link rel="alternate" hreflang="{m[1]}" href="{xml_escape(alternates[m[1]])}"/>',
                          page)
            page = re.sub(r'<link rel="canonical" href="[^"]*"/>',
                          lambda _: f'<link rel="canonical" href="{xml_escape(alternates[lang])}"/>', page, count=1)
            page = re.sub(
                r'<meta property="og:title" content="[^"]*"/>',
                lambda _: f'<meta property="og:title" content="{xml_escape(label, {chr(34): "&quot;"})} · HISTOR"/>',
                page, count=1,
            )
            page = re.sub(
                r'<meta property="og:url" content="[^"]*"/>',
                lambda _: f'<meta property="og:url" content="{xml_escape(alternates[lang])}"/>',
                page, count=1,
            )
        page = page.replace('<div id="view" aria-live="polite"></div>',
                            f'<div id="view" aria-live="polite">{_safe_view_html(record)}</div>', 1)
        return Response(page, media_type="text/html; charset=utf-8", headers={"Cache-Control": "no-cache"})

    mongodb_guide = settings.landing_dir / MONGODB_GUIDE.lstrip("/")

    @app.api_route(MONGODB_GUIDE, methods=["GET", "HEAD"], include_in_schema=False)
    def mongodb_read_only_guide() -> Response:
        if not mongodb_guide.is_file():
            raise HTTPException(status_code=404, detail="guide missing")
        return Response(mongodb_guide.read_text(encoding="utf-8"), media_type="text/html")

    @app.get("/s/{target_id}", include_in_schema=False)
    def server_page(request: Request, target_id: str, lang: str = "en", approval_relaxing: bool = False,
                    event: int | None = Query(None, ge=1, le=_ID_MAX)) -> Response:
        """The desk, with this server's own title and description in the HTML: what a search engine
        and a link preview read. Facts only — HISTOR never calls a server safe."""
        page = spa(request)
        t = store.target(target_id) if re.fullmatch(r"[0-9a-f]{16}", target_id) else None
        if t is None:
            if approval_relaxing and event is not None:
                raise HTTPException(status_code=404, detail="unknown server")
            return page
        lang = lang if lang in CARD_TEXT else "en"
        copy = CARD_TEXT[lang]
        package = t["transport"] == "stdio"
        title = copy["title_package" if package else "title_remote"].format(name=t["title"] or t["name"])
        desc = copy["description"].format(endpoint=t["endpoint"])
        summary = _server_summary(t, copy)
        if summary:
            desc = summary + " " + desc
        if package:
            desc += " " + copy["sandbox"]

        base_url = f"{settings.public_base}/s/{target_id}"
        variants = {code: base_url if code == "en" else f"{base_url}?lang={code}" for code in CARD_TEXT}
        alternates = {**variants, "x-default": base_url}
        url = variants[lang]
        html = page.body.decode("utf-8").replace('<html lang="en">', f'<html lang="{xml_escape(lang)}">', 1)
        html = re.sub(r"<title>.*?</title>", lambda _: f"<title>{xml_escape(title)}</title>", html, count=1, flags=re.S)
        html = re.sub(
            r'<link rel="alternate" hreflang="([^"]+)" href="[^"]*"/>',
            lambda m: f'<link rel="alternate" hreflang="{xml_escape(m[1])}" href="{xml_escape(alternates[m[1]])}"/>',
            html,
        )
        html = re.sub(r'<link rel="canonical" href="[^"]*"/>', f'<link rel="canonical" href="{xml_escape(url)}"/>', html, count=1)
        for attribute, key, value in (
            ("name", "description", desc), ("property", "og:title", title),
            ("property", "og:description", desc), ("property", "og:url", url),
        ):
            escaped = xml_escape(value, {'"': "&quot;"})
            tag = f'<meta {attribute}="{xml_escape(key)}" content="{escaped}"/>'
            html = re.sub(
                rf'<meta {attribute}="{key}" content="[^"]*"/>',
                lambda _, tag=tag: tag,
                html, count=1,
            )
        if approval_relaxing:
            record = _approval_prerender(t, lang, _approval_record(target_id, event))
            html = _approval_atom_discovery(html, f"/feed.xml?watch={target_id}&{APPROVAL_FILTER}")
        else:
            tools = store.blob_text(t["current_toolset"], "toolset") if t["current_toolset"] else None
            latest = store.changes(limit=1, target_id=target_id) if t["changes"] else []
            record = _server_prerender(t, tools, lang, latest[0] if latest else None)
        html = html.replace('<div id="view" aria-live="polite"></div>',
                            f'<div id="view" aria-live="polite">{_safe_view_html(record)}</div>', 1)
        # schema.org for this server (the page, the server, its publisher as breadcrumb): after the site's own block.
        html = html.replace("</head>", '<script type="application/ld+json">'
                            + pages_mod.server_jsonld(t, settings.public_base) + "</script></head>", 1)
        return Response(html, media_type="text/html; charset=utf-8", headers={"Cache-Control": "no-cache"})

    # -- pages rendered whole on the server (histor.pages) -----------------------------------
    # Who declares their tool sets, one page per publisher namespace, the week in numbers. English only.

    page_cache: dict[str, tuple[float, Any]] = {}
    page_cache_lock = threading.Lock()

    def _cached(key: str, ttl_s: float, make: Any) -> Any:
        now = time.monotonic()
        with page_cache_lock:
            hit = page_cache.get(key)
            if hit and now - hit[0] < ttl_s:
                return hit[1]
        value = make()
        with page_cache_lock:
            if len(page_cache) > 2000:
                page_cache.clear()
            page_cache[key] = (now, value)
        return value

    def _now() -> str:
        return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    def _whole_page(request: Request, page: pages_mod.Page, path: str) -> Response:
        html = _desk_shell(request, desk_first=True).body.decode("utf-8")
        url = settings.public_base + path
        html = _stamp_route_meta(html, title=page.title, description=page.description, canonical=url)
        # One language: every hreflang alternate is this page.
        html = re.sub(r'<link rel="alternate" hreflang="([^"]+)" href="[^"]*"/>',
                      lambda m: f'<link rel="alternate" hreflang="{xml_escape(m[1])}" href="{xml_escape(url)}"/>', html)
        html = html.replace('<div id="view" aria-live="polite"></div>',
                            f'<div id="view" aria-live="polite">{_safe_view_html(page.html)}</div>', 1)
        return Response(html, media_type="text/html; charset=utf-8", headers={"Cache-Control": "public, max-age=300"})

    def _declared_rows() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        return _cached("declared", 300, lambda: (store.signed_declarations(), store.registry_declarations()))

    @app.api_route("/declared", methods=["GET", "HEAD"], include_in_schema=False)
    def declared_page(request: Request) -> Response:
        signed, declared = _declared_rows()
        return _whole_page(request, pages_mod.declared_page(signed, declared, _now()), "/declared")

    @app.get("/api/v1/declared")
    def declared_index() -> dict[str, Any]:
        """Servers whose publisher declares a tool set: signed statements that verify, and unsigned
        declarations, each with whether the declared digest is the one HISTOR reads now."""
        signed, declared = _declared_rows()
        return pages_mod.declared_json(signed, declared, _now())

    @app.api_route("/p/{namespace}", methods=["GET", "HEAD"], include_in_schema=False)
    def publisher_page(request: Request, namespace: str) -> Response:
        if not pages_mod.NAMESPACE.fullmatch(namespace):
            raise HTTPException(status_code=404, detail="unknown publisher")
        rows, total = _cached(f"p:{namespace}", 300, lambda: store.publisher_targets(namespace, pages_mod.PUBLISHER_ROWS))
        if not total:
            raise HTTPException(status_code=404, detail="unknown publisher")
        signed, declared = _declared_rows()
        verified = {r["id"] for r in pages_mod.verified_rows(signed)}
        page = pages_mod.publisher_page(namespace, rows, total, {r["id"] for r in declared}, verified)
        return _whole_page(request, page, f"/p/{namespace}")

    @app.api_route("/zh", methods=["GET", "HEAD"], include_in_schema=False)
    def chinese_page(request: Request) -> Response:
        rows, total = _cached("zh", 600, lambda: store.chinese_targets(pages_mod.CHINESE_ROWS))
        response = _whole_page(request, pages_mod.chinese_page(rows, total), "/zh")
        body = response.body.decode("utf-8").replace('<html lang="en">', '<html lang="zh-Hans">', 1)
        return Response(body, media_type="text/html; charset=utf-8", headers={"Cache-Control": "public, max-age=300"})

    FIRST_WEEK = (2026, 39)   # the log's first observations are of 2026-09-23

    def _week(slug: str, *, count: bool = True) -> tuple[dict[str, Any] | None, bool]:
        """The numbers of an ISO week and whether it is over. A finished week is counted once and kept
        (counting takes seconds on the production log); with ``count=False`` a week not yet counted is None."""
        bounds = pages_mod.week_bounds(slug)
        m = pages_mod.WEEK.fullmatch(slug)
        if not bounds or not m or (int(m[1]), int(m[2])) < FIRST_WEEK:
            raise HTTPException(status_code=404, detail="no such week")
        start, end = bounds
        now = _now()
        if start > now:
            raise HTTPException(status_code=404, detail="that week has not begun")
        complete = end <= now
        if not complete:
            return _cached(f"week:{slug}", 600, lambda: store.week_numbers(start, end)), False
        key = f"weekly.numbers/1:{slug}"

        def load() -> dict[str, Any]:
            kept = store.get_meta(key)
            if kept:
                return json.loads(kept)
            numbers = store.week_numbers(start, end)
            store.set_meta_value(key, json.dumps(numbers, ensure_ascii=False))
            return numbers
        if not count:
            kept = store.get_meta(key)
            return (json.loads(kept) if kept else None), True
        return _cached(f"week:{slug}", 86400, load), True

    def _week_response(request: Request, slug: str) -> Response:
        numbers, complete = _week(slug)
        earlier = [w for w in pages_mod.previous_weeks(slug, 9)[1:]
                   if (int(w[:4]), int(w[6:])) >= FIRST_WEEK]
        start = datetime.strptime(numbers["until"], "%Y-%m-%dT%H:%M:%SZ")
        later = pages_mod.week_slug(start.date()) if numbers["until"] <= _now() else None
        page = pages_mod.week_page(slug, numbers, complete=complete, earlier=earlier, later=later)
        return _whole_page(request, page, f"/weekly/{slug}")

    @app.api_route("/weekly", methods=["GET", "HEAD"], include_in_schema=False)
    def weekly_latest(request: Request) -> Response:
        return _week_response(request, pages_mod.last_complete_week(datetime.now(UTC)))

    @app.get("/weekly/feed.xml", include_in_schema=False)
    def weekly_feed() -> Response:
        last = pages_mod.last_complete_week(datetime.now(UTC))
        slugs = [w for w in pages_mod.previous_weeks(last, 8) if (int(w[:4]), int(w[6:])) >= FIRST_WEEK]
        # The newest week is counted here if nobody has asked for it yet; older ones appear in the feed
        # once counted (their pages count them), so one request never counts eight weeks.
        weeks = [(slug, numbers) for i, slug in enumerate(slugs)
                 if (numbers := _week(slug, count=i == 0)[0]) is not None]
        return Response(pages_mod.week_feed(settings.public_base, weeks), media_type="application/atom+xml",
                        headers={"Cache-Control": "public, max-age=3600"})

    @app.api_route("/weekly/{slug}", methods=["GET", "HEAD"], include_in_schema=False)
    def weekly_page(request: Request, slug: str) -> Response:
        return _week_response(request, slug)

    @app.get("/api/v1/weekly/{slug}")
    def weekly_numbers(slug: str) -> dict[str, Any]:
        """Counts of what the log recorded in one ISO week (``2026-W48``), Monday 00:00 UTC to the next."""
        numbers, complete = _week(slug)
        return {"type": "histor.week/v1", "week": slug, "complete": complete, **numbers}

    def _publisher_pages() -> list[tuple[str, int]]:
        return _cached("publishers", 6 * 3600, lambda: pages_mod.publisher_namespaces(store.observed_names()))

    @app.get("/sitemap-publishers.xml", include_in_schema=False)
    def sitemap_publishers() -> Response:
        urls = "".join(f"<url><loc>{xml_escape(settings.public_base)}/p/{xml_escape(ns)}</loc></url>"
                       for ns, _count in _publisher_pages()[:40_000])
        return Response(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
                        media_type="application/xml")

    SITEMAP_PAGE = 40_000

    @app.get("/robots.txt", include_in_schema=False)
    def robots() -> Response:
        # Label documents, browser events and badge images are not pages: they took over half of the
        # crawl budget the server pages need. /api/v1/servers/, /issuer, /changes, /stats and /log stay
        # open, because the desk renders the pages from them and a blocked fetch would render "unreachable".
        return Response("User-agent: *\nDisallow: /api/v1/admin/\nDisallow: /api/v1/labels/\n"
                        "Disallow: /api/v1/journey/\nDisallow: /badge/\n"
                        f"Sitemap: {settings.public_base}/sitemap.xml\n",
                        media_type="text/plain")

    @app.get("/sitemap.xml", include_in_schema=False)
    def sitemap_index() -> Response:
        pages = max(1, -(-store.count_observed_targets() // SITEMAP_PAGE))
        items = "".join(f"<sitemap><loc>{xml_escape(settings.public_base)}/sitemap-{n}.xml</loc></sitemap>" for n in range(pages))
        return Response('<?xml version="1.0" encoding="UTF-8"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                        f"<sitemap><loc>{xml_escape(settings.public_base)}/sitemap-site.xml</loc></sitemap>"
                        f"<sitemap><loc>{xml_escape(settings.public_base)}/sitemap-publishers.xml</loc></sitemap>{items}</sitemapindex>",
                        media_type="application/xml")

    @app.get("/sitemap-site.xml", include_in_schema=False)
    def sitemap_site() -> Response:
        routes = SPA_ROUTES + ((MONGODB_GUIDE,) if mongodb_guide.is_file() else ())
        routes += tuple(r for r in settings.sitemap_extra if r not in routes)
        last = pages_mod.last_complete_week(datetime.now(UTC))
        routes += ("/declared", "/zh", "/weekly") + tuple(
            f"/weekly/{w}" for w in pages_mod.previous_weeks(last, 26) if (int(w[:4]), int(w[6:])) >= FIRST_WEEK)
        urls = "".join(f"<url><loc>{xml_escape(settings.public_base)}{xml_escape(r)}</loc></url>" for r in routes)
        return Response(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
                        media_type="application/xml")

    @app.get("/sitemap-{n}.xml", include_in_schema=False)
    def sitemap_page(n: int) -> Response:
        if n < 0 or n > 1000:
            raise HTTPException(status_code=404, detail="no such sitemap")
        rows = store.observed_target_ids(SITEMAP_PAGE, n * SITEMAP_PAGE)
        urls = "".join(f"<url><loc>{xml_escape(settings.public_base)}/s/{tid}</loc>"
                       + (f"<lastmod>{str(last)[:10]}</lastmod>" if last else "") + "</url>" for tid, last in rows)
        return Response(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
                        media_type="application/xml")

    if (settings.landing_dir / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=settings.landing_dir / "assets"), name="assets")

    # -- health + identity ----------------------------------------------------------

    # HEAD too: shields.io/website and other probes use HEAD; 405 reads as "live | down".
    @app.api_route("/health", methods=["GET", "HEAD"])
    def health() -> dict[str, Any]:
        sth = store.latest_sth()
        return {
            "ok": True,
            "service": "histor",
            "version": __version__,
            "profile": settings.profile,
            "store": store.backend_type,
            "tree_size": sth["treeSize"] if sth else 0,
            "crawl_running": services.crawler.running_since is not None,
            "last_crawl_error": last_crawl_error(),
        }

    @app.get("/api/v1/issuer")
    def issuer() -> dict[str, Any]:
        from awr import parse_did_key

        return {
            "did": services.key.did,
            "publicKeyHex": parse_did_key(services.key.did).hex(),
            "name": "HISTOR",
            "profile": "MTL/1",
            "profileUrl": "https://github.com/alexar76/aicom/blob/main/awr/adoption/mcp-trust-label/PROFILE.md",
            "warden": store.get_meta("warden_package"),
            "patternSet": store.get_meta("pattern_set"),
            "recordSet": store.get_meta("record_set"),
            "logType": "RFC 9162 Merkle tree over JCS(label); STH type histor.sth/v1",
            # histor-tlog/2: the same head as a C2SP checkpoint, and this instance as a witness.
            "checkpoint": {
                "format": "c2sp.org/tlog-checkpoint",
                "origin": settings.checkpoint_origin,
                "vkey": vkey(settings.checkpoint_origin, LOG_KEY_TYPE, services.key.public_key_bytes),
                # Unchanged for an origin on the public host; a log whose origin is elsewhere names that place.
                "url": (f"{settings.public_base}/checkpoint" if settings.log_url.startswith(settings.public_base + "/")
                        else f"{settings.log_url}/checkpoint"),
                "tiles": {"format": "c2sp.org/tlog-tiles", "prefix": f"{settings.log_url}/"},
                # The log's second verifier key: an ML-DSA-44 checkpoint cosignature under the origin
                # (key type 0x06), on every head from fromTreeSize on. Absent when the log has none.
                **({"mldsa44": {"vkey": services.checkpoint_cosigner.vkey,
                                "fromTreeSize": services.checkpoint_cosigner.from_size}}
                   if services.checkpoint_cosigner else {}),
            },
            "witness": {
                "name": settings.cosigner_name,
                "vkey": vkey(settings.cosigner_name, COSIGNATURE_V1_TYPE, services.witness.key.public_key_bytes),
                "submission": f"{settings.public_base}/witness/v1",
                "monitoring": f"{settings.public_base}/witness/v1/logs",
                "knownLogs": sorted(services.witness.known),
            } if services.witness else None,
            "source": "https://github.com/alexar76/histor",
        }

    @app.get("/api/v1/stats")
    def stats() -> dict[str, Any]:
        run = store.last_run(finished_only=True)
        sth = store.latest_sth()
        counts = store.target_counts()
        out: dict[str, Any] = {
            "generatedAt": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "targets": counts,
            "changes": {
                "last24h": store.count_changes_since(_ago(1)),
                "last7d": store.count_changes_since(_ago(7)),
                "last30d": store.count_changes_since(_ago(30)),
            },
            "log": {"treeSize": sth["treeSize"], "rootHash": sth["rootHash"], "sthTimestamp": sth["timestamp"]} if sth else
                   {"treeSize": 0},
            "clientReports": {"last7d": store.client_report_total(_ago(7)[:10])},
            "crawl": {
                "running": services.crawler.running_since is not None,
                "runningSince": services.crawler.running_since,
                "progress": services.crawler.progress,
                "intervalSeconds": settings.crawl_interval_s,
                "lastError": last_crawl_error(),
                "sandboxHosts": (1 + len(settings.sandbox_extra)) if settings.sandbox_enabled else 0,
            },
            "remotePolling": {
                "enabled": settings.remote_interval_s > 0,
                "runningSince": services.crawler.remote_running_since,
                "intervalSeconds": settings.remote_interval_s,
                "changedIntervalSeconds": min(settings.remote_interval_s, settings.remote_changed_interval_s),
                "changeWindowSeconds": settings.remote_change_window_s,
                "minimumChanges": 2,
                "lastError": _public_run_error(services.remote_error),
                **services.crawler.remote_schedule.stats(datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")),
            },
        }
        remote_run = store.last_run(kind="remote")
        if remote_run:
            if "error" in remote_run["stats"]:
                remote_run["stats"]["error"] = _public_run_error(remote_run["stats"]["error"])
            out["remotePolling"]["lastRun"] = remote_run
        if run:
            s = run["stats"]
            # A run that continued a cycle after a restart, or was interrupted itself, reports the
            # cycle: what every run of it committed, not only this run's part.
            c = s.get("cycle") or {}
            out["lastRun"] = {
                "id": run["id"],
                "startedAt": run["started_at"],
                "finishedAt": run["finished_at"],
                "registryServers": s.get("registry_servers"),
                "registryEndpoints": s.get("registry_endpoints"),
                "curatedEndpoints": s.get("curated_endpoints", 0),
                "remoteSchedule": s.get("remote_schedule"),
                "notAttempted": s.get("not_attempted", {}),
                "attempted": c.get("attempted", s.get("attempted")),
                "statuses": c.get("statuses", s.get("statuses", {})),
                "labelsIssued": c.get("labels_issued", s.get("labels_issued", {})),
                "changes": c.get("changes", s.get("changes")),
                "cycle": {"startedAt": c.get("startedAt"), "runs": c.get("runs")} if c else None,
                "sandboxHosts": s.get("sandbox_hosts"),
                # Servers whose registry entry declares tool sets, and entries skipped with the reason.
                "declaredToolSets": s.get("declared_tool_sets"),
                "error": _public_run_error(s.get("error")),
            }
        return out

    hosts_cache: dict[str, Any] = {"at": 0.0, "body": None}

    @app.get("/api/v1/stats/hosts")
    def stats_hosts(limit: int = Query(15, ge=1, le=50)) -> dict[str, Any]:
        """Endpoints per host among dialled targets. Cached: it walks every target row."""
        if hosts_cache["body"] is None or time.monotonic() - hosts_cache["at"] > 600:
            from collections import Counter
            from urllib.parse import urlsplit

            counts = Counter(
                (urlsplit(t["endpoint"]).hostname or "?")
                for t in store.all_targets() if not t["delisted"] and not t["skip_reason"]
            )
            hosts_cache.update(at=time.monotonic(), body={
                "hosts": [{"host": h, "endpoints": n} for h, n in counts.most_common(50)],
                "distinctHosts": len(counts),
            })
        body = hosts_cache["body"]
        return {"hosts": body["hosts"][:limit], "distinctHosts": body["distinctHosts"]}

    # Remote servers HISTOR does not read because their robots.txt says so (histor.robots). Said out loud: how many,
    # under which rule, and which servers, so a reader of HISTOR's coverage sees the gap and why it is there.
    robots_cache: dict[str, Any] = {"at": 0.0, "body": None}
    robots_rule = re.compile(r"'([^']*)' in the '(User-agent: [^']*)' group")

    def _robots_body() -> dict[str, Any]:
        if robots_cache["body"] is None or time.monotonic() - robots_cache["at"] > 600:
            from collections import Counter
            from urllib.parse import urlsplit

            remote = 0
            blocked: list[dict[str, Any]] = []
            for t in store.all_targets():
                if t["delisted"] or t["transport"] == "stdio":
                    continue
                remote += 1
                if t["last_status"] in ("robots-disallowed", "robots-unreachable"):
                    m = robots_rule.search(t["last_detail"] or "")
                    blocked.append({"id": t["id"], "name": t["name"], "endpoint": t["endpoint"],
                                    "status": t["last_status"], "rule": m.group(1) if m else None,
                                    "group": m.group(2) if m else None, "detail": t["last_detail"],
                                    "since": t["last_attempt"]})
            origin = lambda b: "{0.scheme}://{0.netloc}".format(urlsplit(b["endpoint"]))  # noqa: E731
            rules = Counter((b["rule"], b["group"]) for b in blocked if b["status"] == "robots-disallowed")
            rule_origins: dict[tuple, set] = {}
            for b in blocked:
                rule_origins.setdefault((b["rule"], b["group"]), set()).add(origin(b))
            robots_cache.update(at=time.monotonic(), body={
                "generatedAt": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "remote": remote,
                "robotsDisallowed": sum(b["status"] == "robots-disallowed" for b in blocked),
                "robotsUnreachable": sum(b["status"] == "robots-unreachable" for b in blocked),
                "origins": len({origin(b) for b in blocked}),
                "namingHistor": sum(b["group"] == "User-agent: histor" for b in blocked),
                "rules": [{"rule": r, "group": g, "servers": n, "origins": len(rule_origins[(r, g)])}
                          for (r, g), n in rules.most_common(30)],
                "servers": blocked,
            })
        return robots_cache["body"]

    @app.get("/api/v1/stats/robots")
    def stats_robots() -> dict[str, Any]:
        """Remote servers HISTOR leaves alone because of robots.txt, and the rules that keep it out. Cached 10 minutes."""
        body = _robots_body()
        return {k: v for k, v in body.items() if k != "servers"} | {
            "howToAllow": "https://histor.modelmarket.dev/#crawler",
            "list": "/api/v1/stats/robots/servers"}

    @app.get("/api/v1/stats/robots/servers")
    def stats_robots_servers(offset: int = Query(0, ge=0, le=10_000_000),
                             limit: int = Query(500, ge=1, le=2000)) -> dict[str, Any]:
        """The servers themselves, paged: id, name, endpoint, status, the rule and its group, HISTOR's note."""
        body = _robots_body()
        rows = body["servers"]
        return {"generatedAt": body["generatedAt"], "total": len(rows), "offset": offset, "limit": limit,
                "servers": rows[offset:offset + limit]}

    # -- servers --------------------------------------------------------------------

    _LOOKUP = object()

    def target_summary(t: dict[str, Any], pred: Any = _LOOKUP) -> dict[str, Any]:
        # Across a log switch: firstPinned, unchangedSince and changes include the predecessor log's record of the
        # server (histor.lineage_view); thisLog keeps what this log alone recorded.
        own = t
        if pred is _LOOKUP:
            pred = store.predecessor_servers([t["id"]]).get(t["id"])
        t = lineage_view.merged(t, pred)
        message, state = badge.badge_state(t)
        out = {
            "id": t["id"], "name": t["name"], "title": t["title"], "endpoint": t["endpoint"],
            "transport": t["transport"], "version": t["version"], "repository": t["repository"],
            "website": t["website"], "delisted": bool(t["delisted"]), "skipReason": t["skip_reason"],
            "lastStatus": t["last_status"], "lastDetail": t["last_detail"], "lastAttempt": t["last_attempt"],
            "lastObserved": t["last_ok"], "toolCount": t["current_count"], "subjectDigest": t["current_subject"],
            "toolSetDigest": t["current_toolset"], "firstPinned": t["first_pinned"],
            "unchangedSince": t["unchanged_since"], "observations": t["ok_observations"],
            "attempts": t["observations"], "changes": t["changes"],
            "blockMatches": t["block_matches"], "adviseMatches": t["advise_matches"],
            "recordMatches": t["record_matches"], "state": state, "badgeText": message,
            "classifierModel": t["classifier_model"], "classifierFlags": t["classifier_flags"],
            "packageVersion": t.get("package_version"), "packageSignals": _json_or_none(t.get("package_signals")),
            # Annotations, _meta and the other members MTL/1 does not digest (histor.extras); "" is
            # "observed, none", null "not observed since HISTOR started keeping them".
            "toolExtrasDigest": t.get("current_extras"),
            # Why there is no tool-set digest, from MTL/1.2's closed list: nothing read, or read and
            # declined by the profile. The server page adds the code and the revision that decided it.
            "noDigest": None if t["current_toolset"] else
                        {"reason": "not_digestible" if t["current_subject"] else "not_observed"},
        }
        if pred:
            out["thisLog"] = lineage_view.this_log(own)
        return out

    def no_digest_detail(t: dict[str, Any]) -> dict[str, Any] | None:
        """``noDigest`` with the code and profile revision of the label that declined the current set.

        Walks the target's chain back to the label about the current subject that names an
        ``MTL-NUM`` or ``MTL-SUBJ`` code. ``profileRevision`` is null for a label issued before
        MTL/1.2 put it in labels; ``decidedAt`` is that label's observedAt, so a reader can tell a
        set refused under 1.0 (before 2026-10-31) from one refused under the current rules.
        """
        out = target_summary(t)["noDigest"]
        if out is None or out["reason"] != "not_digestible":
            return out
        label_id = t.get("chain_label")
        for _ in range(64):
            row = store.label(label_id) if label_id else None
            if row is None:
                break
            doc = json.loads(row["body"])
            mtl = doc["credentialSubject"]["mcpTrustLabel"]
            if doc["credentialSubject"]["verifiedWork"].get("digestSRI") == t["current_subject"]:
                code = next((str(r["code"]) for r in mtl.get("reasons") or []
                             if str(r.get("code") or "").startswith(("MTL-NUM-", "MTL-SUBJ-"))), None)
                if code:
                    return {**out, "code": code, "profileRevision": mtl.get("profileRevision"),
                            "decidedAt": mtl.get("observedAt")}
            label_id = (mtl.get("priorLabel") or {}).get("id")
        return out

    if settings.subregistry:
        # The MCP registry's v0.1 routes over HISTOR's copy of the registry (histor.subregistry).
        subregistry.mount(app, services, allowed=lambda request: limiter.allow(f"subregistry:{client_ip(request)}", 600, 60))

    @app.get("/api/v1/servers")
    def servers(q: str = Query("", max_length=200), state: str = Query("all", max_length=20),
                limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0, le=10_000_000),
                sort: Literal["changes", "steady"] = "changes",
                fields: Literal["names", "all"] = "names",
                audience: Literal["zh"] | None = None) -> dict[str, Any]:
        # fields=all also searches the registry description; sort=steady puts the servers an agent can
        # rely on first; audience=zh puts the servers meant for Chinese readers first (store.search_targets).
        total, rows = store.search_targets(q.replace("\x00", "").strip(), state=state, limit=limit, offset=offset,
                                           sort=sort, in_description=fields == "all", audience=audience)
        preds = store.predecessor_servers([r["id"] for r in rows])
        return {"total": total, "offset": offset, "limit": limit, "sort": sort,
                "servers": [target_summary(r, preds.get(r["id"])) for r in rows]}

    def _predecessor(target_id: str, at: str | None = None) -> dict[str, Any] | None:
        """Where this server's history before the switch stays readable: the predecessor log's own record of it.
        Only once this log holds its predecessor leaf (histor.lineage) and the operator named where that log is read.
        Server ids are derived from the server, so the id is the same in both logs."""
        if not settings.predecessor_base:
            return None
        row = store.get_meta("lineage_predecessor")
        if not row:
            return None
        try:
            origin = json.loads(row).get("origin")
        except (TypeError, ValueError, AttributeError):
            origin = None
        query = f"?at={quote(at, safe='')}" if at else ""
        # The record (JSON), not the predecessor's desk page: that page reads /api/v1/… from the site root, which
        # is this log once the successor took the address over.
        out = {"origin": origin, "record": f"{settings.predecessor_base}/api/v1/servers/{target_id}{query}"}
        # What the predecessor held about the server when it was frozen (migration 028), when imported.
        held = lineage_view.predecessor_record(store.predecessor_servers([target_id]).get(target_id))
        if held:
            out.update(held)
        return out

    # The predecessor's record of a server, read once and kept (histor.predecessor_reader); a test may supply its own.
    reader = getattr(services, "predecessor_reader", None) or predecessor_reader.PredecessorReader(
        settings.predecessor_base)

    def _earlier(target_id: str, at: str | None = None) -> dict[str, Any] | None:
        """The predecessor's record of this server when this log has a predecessor and it knew the server."""
        if not settings.predecessor_base or not store.get_meta("lineage_predecessor"):
            return None
        if not _predecessor_knew(target_id):
            return None  # the predecessor never pinned it (its final snapshot says so): nothing to add
        return reader.record(target_id, at)

    def _predecessor_knew(target_id: str) -> bool:
        """Whether the predecessor's final snapshot, as imported (migration 028), names this server: only then is its
        record asked for. Without an import nothing is asked."""
        return store.has_predecessor_servers() and bool(store.predecessor_servers([target_id]))

    def _with_earlier(rows: list[dict[str, Any]], old_rows: Any, cap: int, pointer: dict[str, Any] | None,
                      ) -> list[dict[str, Any]]:
        """This log's rows as before, newest first, then the predecessor's, each marked with its log (``log``: its
        origin); at most ``cap``. This log's own rows stay byte for byte what they were: a row without ``log`` is
        this log's."""
        if not isinstance(old_rows, list):
            return rows[:cap]
        origin = (pointer or {}).get("origin")
        return (list(rows) + predecessor_reader.marked(old_rows, origin))[:cap]

    @app.get("/api/v1/servers/{target_id}")
    def server(target_id: str, approval_relaxing: bool = False,
               event: int | None = Query(None, ge=1, le=_ID_MAX),
               at: str | None = Query(None, max_length=40)) -> Response:
        if at is not None:
            # The timeline around a past moment instead of the newest reads: what an observer comparing an older
            # read of its own needs (histor/digest_xcheck.py). Only the timeline; the rest of the page is "now".
            try:
                moment = datetime.fromisoformat(at.strip().replace("Z", "+00:00"))
            except ValueError:
                raise HTTPException(status_code=422, detail="at must be an RFC 3339 time") from None
            if moment.tzinfo is None:
                raise HTTPException(status_code=422, detail="at must carry a time zone")
            watched = store.target(target_id)
            if watched is None:
                raise HTTPException(status_code=404, detail="unknown server")
            stamp = moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            around = _timeline_runs(store.history_around(target_id, stamp))
            # The tool-set labels that speak for that moment: the read at or before it, and the next one. A record of
            # a call (an AMEP interpretation, a WARDEN call record) is checked against the first; only a label of
            # profile revision 1.3 or later names the extras digest, so only such a label can settle a hint.
            labels = {key: [{**lbl, "methodShort": SHORT.get(lbl["method"], lbl["method"])} for lbl in rows]
                      for key, rows in store.labels_around(target_id, stamp, (OBSERVATION, CONTINUITY)).items()}
            answer = {"server": target_summary(watched), "timelineAt": stamp,
                      "timeline": list(reversed(around)), "labelsAt": labels}
            # A moment before the switch is in the predecessor log: say where to ask (same query there).
            if (earlier := _predecessor(target_id, at.strip())) is not None:
                answer["predecessor"] = earlier
                # And include its timeline around that moment when this log's does not reach back to it, each row
                # marked with its log, so the client needs no second request.
                starts = [r.get("from") for r in around if r.get("from")]
                old = _earlier(target_id, stamp) if not starts or min(starts) > stamp else None
                if old is not None:
                    answer["timeline"] = _with_earlier(answer["timeline"], old.get("timeline"), 200, earlier)
                    for key, rows in (old.get("labelsAt") or {}).items():
                        if not answer["labelsAt"].get(key) and isinstance(rows, list):
                            answer["labelsAt"][key] = rows
                    earlier["included"] = True
            return JSONResponse(answer)
        if approval_relaxing:
            watched = store.target(target_id)
            if watched is None:
                raise HTTPException(status_code=404, detail="unknown server")
            return JSONResponse({"server": target_summary(watched),
                                 "extrasChanges": _approval_record(target_id, event)})
        t = store.target_with_extras(target_id)
        if t is None:
            raise HTTPException(status_code=404, detail="unknown server")
        history = store.history(target_id)
        # Runs of the same outcome collapse into one row: 300 identical "ok" days are one fact. Two
        # versions (package, server-reported or registry-listed) are two facts even when they served
        # the same list, so the versions are in the key.
        runs = _timeline_runs(history)
        # The server-level instructions of the latest observation that read them (histor.instructions).
        latest = next((h for h in history if h["status"] == "ok" and h.get("instructions") is not None), None)
        instructions_page = None
        if latest is not None:
            body = _json_or_none(store.blob_text(latest["instructions"], instructions_mod.KIND)) if latest["instructions"] else None
            instructions_page = {"observedAt": latest["observed_at"], "digest": latest["instructions"] or None,
                                 **({k: body.get(k) for k in ("text", "length", "truncated", "repaired") if k in body}
                                    if isinstance(body, dict) else {})}
        matches = None
        pattern_set = store.get_meta("pattern_set")
        if t["current_toolset"] and pattern_set:
            with store.db.read() as tx:
                row = tx.one("SELECT matches FROM scans WHERE toolset=? AND pattern_set=?", (t["current_toolset"], pattern_set))
            matches = json.loads(row["matches"])[:MAX_MATCHES] if row else None
        descriptor = store.get_blob(t["current_subject"], "descriptor") if t["current_subject"] else None
        classifier = None
        if t["current_toolset"] and t["classifier_model"]:
            classifier = store.classification(t["current_toolset"], t["classifier_model"])
        extras_body = _json_or_none(t["extras_body"])
        extras_digest = t["current_extras"]
        extras_scheme = None
        if extras_digest and isinstance(extras_body, dict):
            extras_scheme = scheme_for_digest(extras_digest, extras_body, t["preferred_extras_scheme"])
        page = {
            "server": {**target_summary(t), "noDigest": no_digest_detail(t),
                       "toolExtrasDigestScheme": extras_scheme},
            "description": t["description"],
            "descriptor": descriptor,
            "patternMatches": matches,
            "classifier": classifier,
            "labels": [{**lbl, "methodShort": SHORT.get(lbl["method"], lbl["method"])} for lbl in store.labels_for(target_id)],
            "timeline": list(reversed(runs))[:100],
            "changes": delivery_links.decorate(store.changes(limit=20, target_id=target_id)),
            "toolExtras": extras_body,
            "extrasChanges": store.extras_changes(target_id, limit=20),
            # What the server sent as `instructions` (a client MAY put it in the system prompt); null: not read yet.
            "instructions": instructions_page,
            "clientReports": store.client_reports(target_id, _ago(30)[:10]),
            # What the publisher says this server lists elsewhere (histor.declared): its word, not observations.
            "declaredToolSets": [declared_public(r) for r in store.declared_toolsets(target_id)],
            "declarationFile": _with_agreement(store.declaration_file(target_id), t, extras_scheme),
            # The operator's server card, read where robots.txt allows (histor.cards): its word, not an observation.
            "serverCard": store.server_card(target_id),
            # What the server listed after `initialize`, when that is another set than the log's (as /check gives
            # it); null otherwise. An observer that opens with a handshake reads this set (histor/digest_xcheck.py).
            "otherRevision": other_revision_public(store.revision_reading(target_id)),
            # Latest publisher-signed SUPP-06 revision HISTOR has verified (histor.signed_revisions).
            "signedRevision": (
                signed_revisions_mod.public(sr) if (
                    sr := (signed_revisions_mod.latest_for_target(store, target_id)
                           or signed_revisions_mod.latest_for_server(store, t["name"]))
                ) else None
            ),
            # The server's history before this log began, in the predecessor log; null when there is none.
            "predecessor": _predecessor(target_id),
        }
        # The predecessor's timeline and changes after this log's own, each of its rows marked with its log ("log"),
        # so the record holds the server's whole history without a second request. predecessor.included says whether
        # they are in (false: the predecessor could not be read just now; the link still works).
        pointer = page["predecessor"]
        old = _earlier(target_id) if pointer else None
        page["timeline"] = _with_earlier(page["timeline"], (old or {}).get("timeline"), 100, pointer)
        page["changes"] = _with_earlier(page["changes"], (old or {}).get("changes"), 20, pointer)
        if pointer and _predecessor_knew(target_id):
            pointer["included"] = old is not None
        if t["transport"] == "stdio":
            try:
                page["packageLookalike"] = default_index().check(t["endpoint"])
            except (OSError, ValueError):
                page["packageLookalike"] = None
        # The tool set can be megabytes: spliced in as the stored text instead of parsed and
        # re-serialised on every request.
        tools = store.blob_text(t["current_toolset"], "toolset") if t["current_toolset"] else None
        body = json.dumps(page, ensure_ascii=False)[:-1] + ',"tools":' + (tools or "null") + "}"
        return Response(body, media_type="application/json")

    # -- labels, blobs --------------------------------------------------------------

    @app.get("/api/v1/labels/{label_id}")
    def label(label_id: str) -> Response:
        row = store.label(label_id)
        if row is None:
            raise HTTPException(status_code=404, detail="unknown label")
        return Response(row["body"], media_type=VC_MEDIA, headers={"Cache-Control": "public, max-age=31536000, immutable"})

    @app.get("/api/v1/labels/{label_id}/proof")
    def label_proof(label_id: str, tree_size: int | None = Query(None, ge=1)) -> dict[str, Any]:
        row = store.label(label_id)
        if row is None:
            raise HTTPException(status_code=404, detail="unknown label")
        sth = store.sth(tree_size) if tree_size else store.latest_sth()
        if sth is None or sth["treeSize"] <= row["leaf_index"]:
            raise HTTPException(status_code=409, detail="no signed tree head covers this label yet")
        try:
            proof = services.logbook.inclusion(row["leaf_index"], sth["treeSize"])
        except KeyError as exc:
            raise HTTPException(status_code=410, detail=LOST_NODE) from exc
        return {
            "labelId": label_id,
            "leafIndex": row["leaf_index"],
            "leafInput": "JCS(label document)",
            "sth": sth,
            "inclusionProof": proof,
        }

    def blob_route(kind: str):
        def handler(digest: str) -> Response:
            body = store.blob_text(digest, kind)
            if body is None:
                raise HTTPException(status_code=404, detail=f"unknown {kind}")
            return Response(body, media_type="application/json",
                            headers={"Cache-Control": "public, max-age=31536000, immutable"})
        return handler

    for kind, path in (("descriptor", "descriptors"), ("toolset", "toolsets"), ("pattern-set", "pattern-sets"),
                       ("record-set", "record-sets"), ("toolextras", "tool-extras")):
        app.add_api_route(f"/api/v1/{path}/{{digest:path}}", blob_route(kind), methods=["GET"])

    # -- changes --------------------------------------------------------------------

    @app.get("/api/v1/security-events")
    def security_events(after: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=200), watch: str | None = Query(None, max_length=1800)) -> dict[str, Any]:
        from histor.security_events import events
        ids = watch.split(",") if watch else None
        if ids and (len(ids) > 100 or any(not re.fullmatch(r"[0-9a-f]{16}", v) for v in ids)):
            raise HTTPException(status_code=400, detail="watch requires target ids")
        rows = events(store, after=after, limit=limit, targets=ids)
        return {"events": rows, "nextCursor": rows[-1]["cursor"] if rows else after}

    @app.get("/security-feed.xml")
    def security_feed(watch: str | None = Query(None, max_length=1800)) -> Response:
        from histor.security_events import events
        ids = watch.split(",") if watch else None
        if ids and (len(ids) > 100 or any(not re.fullmatch(r"[0-9a-f]{16}", v) for v in ids)):
            raise HTTPException(status_code=400, detail="watch requires target ids")
        with store.db.read() as tx:
            latest = tx.one("SELECT MAX(seq) AS seq FROM security_events")
        rows = events(store, after=max(0, int((latest or {}).get("seq") or 0) - 200), limit=200, targets=ids)[-50:]
        entries = []
        for row in reversed(rows):
            event = row["event"]
            entries.append("<entry><id>urn:sha256:" + _xml_text(event["id"]) + "</id><title>" + _xml_text(event["kind"] + ": " + event["target"]) +
                           "</title><updated>" + _xml_text(event["observedAt"]) + "</updated><summary>" + _xml_text(json.dumps(event["evidence"], ensure_ascii=False)) + "</summary></entry>")
        updated = rows[-1]["event"]["observedAt"] if rows else datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        body = ('<?xml version="1.0" encoding="utf-8"?><feed xmlns="http://www.w3.org/2005/Atom"><id>' + _xml_text(settings.public_base + "/security-feed.xml") +
                '</id><title>HISTOR security evidence changes</title><updated>' + _xml_text(updated) + '</updated>' + ''.join(entries) + '</feed>')
        return Response(body, media_type="application/atom+xml")

    def _watch_ids(watch: str | None) -> list[str] | None:
        """`watch=id,id,…` — the servers someone follows, as /feed.xml takes them. Ids only, at
        most 100; nothing is stored."""
        if not watch:
            return None
        ids = [v for v in watch.split(",") if v]
        if not ids or len(ids) > 100 or any(not re.fullmatch(r"[0-9a-f]{16}", v) for v in ids):
            raise HTTPException(status_code=400, detail="watch takes up to 100 server ids (16 hex characters)")
        return ids

    def _approval_target(watch: str | None) -> dict[str, Any] | None:
        if watch is None:
            return None
        if not re.fullmatch(r"[0-9a-f]{16}", watch):
            raise HTTPException(status_code=400, detail="approval_relaxing accepts one server id in watch")
        target = store.target(watch)
        if target is None:
            raise HTTPException(status_code=404, detail="unknown server")
        return target

    @app.get("/api/v1/changes")
    def changes(limit: int = Query(50, ge=1, le=200), before: int | None = Query(None, ge=1, le=_ID_MAX),
                after: int | None = Query(None, ge=0, le=_ID_MAX),
                watch: str | None = Query(None, max_length=1800), approval_relaxing: bool = False) -> dict[str, Any]:
        """Newest first, paged back with `before`; or, with `after`, oldest first from that id,
        with `nextCursor` to resume — the incremental read a mirror or a feed consumer needs.
        `watch` limits either to the listed servers. With `approval_relaxing`, use cursors from
        the confirmation-hint history, optionally restricted to one server."""
        if before is not None and after is not None:
            raise HTTPException(status_code=400, detail="use before or after, not both")
        if approval_relaxing:
            _approval_target(watch)
            if after is None:
                rows, cursor = _approval_page(limit, before, watch)
            else:
                rows = store.approval_relaxing_changes(limit=limit, after_id=after, target_id=watch)
                cursor = rows[-1]["id"] if rows else after
            return {"changes": rows, "nextCursor": cursor}
        rows = delivery_links.decorate(
            store.changes(limit=limit, before_id=before, after_id=after, target_ids=_watch_ids(watch)))
        if after is None:
            return {"changes": rows}
        return {"changes": rows, "nextCursor": rows[-1]["id"] if rows else after}

    @app.get("/api/v1/changes/{change_id}")
    def change(change_id: int) -> dict[str, Any]:
        row = store.change(change_id) if 0 < change_id <= _ID_MAX else None
        if row is None:
            raise HTTPException(status_code=404, detail="unknown change")
        return delivery_links.decorate([row])[0]

    # -- what a tool list costs (histor.toolcost) -------------------------------------

    costs = toolcost.CostCache()

    def cost_of(digest: str | None) -> dict[str, Any] | None:
        if not digest:
            return None
        try:
            return costs.get(digest, lambda: store.blob_text(digest, "toolset"))
        except toolcost.CostUnavailable as exc:
            raise HTTPException(status_code=503, detail="this HISTOR counts no tokens (the cost extra is not installed)") from exc
        except toolcost.CostBusy as exc:
            raise HTTPException(status_code=503, detail="the token counter is busy; retry shortly",
                                headers={"Retry-After": "10"}) from exc

    def cost_diff(row: dict[str, Any]) -> dict[str, Any]:
        return toolcost.diff(cost_of(row["from_toolset"]) or toolcost.empty(), cost_of(row["to_toolset"]) or toolcost.empty())

    @app.get("/api/v1/cost/toolsets/{digest:path}")
    def toolset_cost(digest: str) -> dict[str, Any]:
        found = cost_of(digest)
        if found is None:
            raise HTTPException(status_code=404, detail="unknown toolset")
        return {"toolSetDigest": digest, **found}

    @app.get("/api/v1/changes/{change_id}/cost")
    def change_cost(change_id: int) -> dict[str, Any]:
        row = store.change(change_id)
        if row is None:
            raise HTTPException(status_code=404, detail="unknown change")
        return {"change": {"id": row["id"], "targetId": row["target_id"], "name": row["name"], "endpoint": row["endpoint"],
                           "observedAt": row["observed_at"], "fromToolSetDigest": row["from_toolset"],
                           "toToolSetDigest": row["to_toolset"], "fromPackageVersion": row.get("from_package_version"),
                           "toPackageVersion": row.get("to_package_version"),
                           "fromServerVersion": row.get("from_server_version"), "toServerVersion": row.get("to_server_version"),
                           "fromRegistryVersion": row.get("from_registry_version"),
                           "toRegistryVersion": row.get("to_registry_version")},
                **cost_diff(row)}

    @app.get("/api/v1/servers/{target_id}/cost")
    def server_cost(target_id: str, limit: int = Query(20, ge=1, le=50)) -> dict[str, Any]:
        t = store.target(target_id)
        if t is None:
            raise HTTPException(status_code=404, detail="unknown server")
        current = cost_of(t["current_toolset"])
        history = []
        for row in store.changes(limit=limit, target_id=target_id):
            d = cost_diff(row)
            history.append({"id": row["id"], "observedAt": row["observed_at"], "toolCount": d["toolCount"],
                            "totals": {k: d["totals"][k] for k in toolcost.TOTALS},
                            "added": len(d["added"]), "removed": len(d["removed"]), "changed": len(d["changed"]),
                            "cost": f"/api/v1/changes/{row['id']}/cost"})
        return {"server": target_summary(t), "toolSetDigest": t["current_toolset"],
                "current": current, "changes": history}

    @app.get("/api/v1/servers/{target_id}/card")
    def server_card_compare(target_id: str) -> dict[str, Any]:
        """The server's card next to what the server serves, tool by tool (histor.card_compare): which tools
        only one side lists, and for the tools both list, the description text, parameters and output schema
        that differ. Both sides are the publisher's text; HISTOR shows them and judges neither."""
        t = store.target(target_id)
        if t is None:
            raise HTTPException(status_code=404, detail="unknown server")
        card = store.server_card(target_id)
        if card is None:
            raise HTTPException(status_code=404, detail="no server card found for this server")
        served = t["current_toolset"]
        comparison = None
        if card.get("status") == "declared" and card.get("toolSetDigest") and served:
            if card["toolSetDigest"] == served:
                comparison = card_compare.compare([], [])
            else:
                comparison = card_compare.compare(store.get_blob(card["toolSetDigest"], "toolset"),
                                                  store.get_blob(served, "toolset"))
        return {"server": {"id": t["id"], "name": t["name"], "endpoint": t["endpoint"]},
                "card": {k: v for k, v in card.items() if k != "toolNames"},
                "served": {"toolSetDigest": served, "toolCount": t["current_count"], "lastObserved": t["last_ok"],
                           "unchangedSince": t["unchanged_since"]},
                "comparison": comparison, "study": CARD_STUDY}

    @app.get("/api/v1/servers/{target_id}/fingerprints")
    def server_fingerprints(target_id: str, format: str = Query("vercel-ai", max_length=20)) -> dict[str, Any]:
        """The current tool set as per-tool fingerprints in a client's or another record's format
        (histor.fingerprints), so a client compares what it was served without converting anything."""
        if format not in fingerprints.FORMATS:
            raise HTTPException(status_code=400, detail=f"format is one of {', '.join(fingerprints.FORMATS)}")
        t = store.target(target_id)
        if t is None:
            raise HTTPException(status_code=404, detail="unknown server")
        tools = store.get_blob(t["current_toolset"], "toolset") if t["current_toolset"] else None
        if tools is None:
            raise HTTPException(status_code=404, detail="no tool set observed for this server")
        # "" is "observed, no extra members"; None is "observed before HISTOR kept them", when the
        # title and annotations these formats hash are unknown.
        extras_digest = t.get("current_extras")
        extras = store.get_blob(extras_digest, "toolextras") if extras_digest else None
        merged, over_caps = fingerprints.merged_tools(tools, extras)
        complete = [tool for tool in merged if tool.get("name") not in over_caps]
        return {"server": {"id": t["id"], "name": t["name"], "endpoint": t["endpoint"]},
                "format": format, "toolSetDigest": t["current_toolset"], "toolExtrasDigest": extras_digest,
                "lastObserved": t["last_ok"], "unchangedSince": t["unchanged_since"],
                "extrasRecorded": extras_digest is not None,
                "fingerprints": fingerprints.fingerprint_map(complete, format),
                # Tools whose extra members exceeded the storage caps: no fingerprint rather than a wrong one.
                "incomplete": over_caps}

    def approval_feed(watch: str | None) -> Response:
        target = _approval_target(watch)
        if target is None:
            items = store.approval_relaxing_changes(limit=50)
            fallback_updated = "1970-01-01T00:00:00Z"
            feed_path = APPROVAL_FEED_PATH
            scope = "all servers"
        else:
            items = store.extras_changes(target["id"], approval_relaxing=True)
            fallback_updated = target["first_listed"]
            feed_path = f'/feed.xml?watch={target["id"]}&{APPROVAL_FILTER}'
            scope = target["name"]
        updated = max((change["observedAt"] for change in items), default=fallback_updated)
        self_url = xml_escape(settings.public_base + feed_path)
        entries = []
        for change in items:
            target_id = target["id"] if target is not None else change["targetId"]
            event_id = change["id"]
            identity = xml_escape(settings.public_base + _approval_event_path(target_id, event_id, exact=False))
            link = identity
            title = "MCP hints that may remove confirmation"
            if target is None:
                link = xml_escape(settings.public_base + _approval_event_path(target_id, event_id))
                title = f'{change["targetTitle"] or change["targetName"]}: {title}'
            transitions = _approval_transitions(change, 10)
            remaining = change["summary"]["changedTools"] - len(transitions)
            if remaining:
                transitions.append(f"{remaining} more tools")
            summary = _xml_text("; ".join(transitions))
            entries.append(
                f'<entry><id>{identity}</id><title>{_xml_text(title)}</title>'
                f'<updated>{change["observedAt"]}</updated><link href="{link}"/>'
                f'<summary>{summary}. Applies to clients that trust these hints.</summary></entry>'
            )
        body = (
            '<?xml version="1.0" encoding="utf-8"?><feed xmlns="http://www.w3.org/2005/Atom">'
            f'<id>{self_url}</id><title>HISTOR — confirmation hints · {_xml_text(scope)}</title>'
            f'<updated>{updated}</updated><author><name>HISTOR</name></author>'
            f'<link rel="self" href="{self_url}"/>' + "".join(entries) + "</feed>"
        )
        return Response(body, media_type="application/atom+xml")

    @app.get("/feed.xml")
    def feed(watch: str | None = Query(None, max_length=1800), approval_relaxing: bool = False) -> Response:
        """All changes, or with ``watch=<id>,<id>,…`` (up to 100 target ids, as /check and the server
        pages give them) only those servers' and packages'. With ``approval_relaxing``, follow
        explicit confirmation-hint flips across all servers or for one watched server."""
        if approval_relaxing:
            return approval_feed(watch)
        watched: list[str] | None = None
        if watch is not None:
            watched = sorted({w for w in watch.split(",") if re.fullmatch(r"[0-9a-f]{16}", w)})[:100]
            if not watched:
                raise HTTPException(status_code=400, detail="watch takes target ids (16 hex characters), comma-separated")
        items = store.changes(limit=50, target_ids=watched)
        updated = items[0]["observed_at"] if items else datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        entries = []
        for c in items:
            s = c["summary"]
            parts = []
            if shorts := diffing.changed_short_links(s):
                parts.append(f"NEW LINK SHORTENER: {', '.join(shorts[:10])}")
            if s.get("newAddresses"):
                total = s.get("newAddressesTotal", len(s["newAddresses"]))
                more = f" (+{total - 10} more)" if total > 10 else ""
                parts.append(f"NEW OUTSIDE ADDRESSES: {', '.join(s['newAddresses'][:10])}{more}")
            if s["added"]:
                parts.append(f"added: {', '.join(s['added'][:10])}")
            if s["removed"]:
                parts.append(f"removed: {', '.join(s['removed'][:10])}")
            if s["modified"]:
                parts.append(f"modified: {', '.join(m['tool'] for m in s['modified'][:10])}")
            link = f"{settings.public_base}/s/{c['target_id']}"
            entries.append(
                "<entry>"
                f"<id>{_xml_text(settings.public_base)}/changes/{c['id']}</id>"
                f"<title>{_xml_text(c['name'])}: tool definitions changed</title>"
                f"<updated>{c['observed_at']}</updated>"
                f'<link href="{_xml_text(link)}"/>'
                f"<summary>{_xml_text('; '.join(parts) or 'definitions changed')} — {_xml_text(c['endpoint'])}</summary>"
                "</entry>"
            )
        self_url = f"{settings.public_base}/feed.xml" + (f"?watch={','.join(watched)}" if watched else "")
        body = (
            '<?xml version="1.0" encoding="utf-8"?><feed xmlns="http://www.w3.org/2005/Atom">'
            f"<id>{xml_escape(self_url)}</id><title>HISTOR — MCP tool-definition changes{' (watched)' if watched else ''}</title>"
            f"<updated>{updated}</updated><author><name>HISTOR</name></author>"
            f'<link rel="self" href="{xml_escape(self_url)}"/>' + "".join(entries) + "</feed>"
        )
        return Response(body, media_type="application/atom+xml")

    # -- log ------------------------------------------------------------------------

    @app.get("/api/v1/log/sth")
    def latest_sth() -> dict[str, Any]:
        sth = store.latest_sth()
        if sth is None:
            raise HTTPException(status_code=404, detail="the log is empty")
        return sth

    @app.get("/api/v1/log/sth/{tree_size}")
    def sth_at(tree_size: int) -> dict[str, Any]:
        sth = store.sth(tree_size)
        if sth is None:
            raise HTTPException(status_code=404, detail="no signed tree head at that size")
        return sth

    def _checkpoint(sth: dict[str, Any]) -> str:
        """The STH as a C2SP checkpoint note: the log's signature line, its ML-DSA-44 line when it
        has such a key and the head is not older than it, then every cosignature line a witness
        returned for that size (histor-tlog/2 §4.4)."""
        note = sign_checkpoint(services.key, settings.checkpoint_origin, int(sth["treeSize"]),
                               bytes.fromhex(sth["rootHash"]))
        own = services.checkpoint_cosigner.line(sth) if services.checkpoint_cosigner else ""
        return note + own + "".join(store.cosignature_lines(int(sth["treeSize"])))

    @app.get("/checkpoint")
    def latest_checkpoint() -> Response:
        sth = store.latest_sth()
        if sth is None:
            raise HTTPException(status_code=404, detail="the log is empty")
        return Response(_checkpoint(sth), media_type="text/plain; charset=utf-8",
                        headers={"Cache-Control": "no-cache"})

    # c2sp.org/tlog-tiles under tiles_path (set at the top of create_app).
    @app.get(tiles_path + "/checkpoint")
    def tiles_checkpoint() -> Response:
        return latest_checkpoint()

    @app.get(tiles_path + "/tile/{path:path}")
    def tile(path: str) -> Response:
        try:
            wanted = parse_tile_path(path)
            with store.db.read() as tx:
                data = read_tile(tx, wanted)
        except TileError as exc:
            raise HTTPException(status_code=404, detail=_client_detail(exc)) from exc
        except TileIntegrityError as exc:
            raise HTTPException(status_code=500, detail=_client_detail(exc)) from exc
        # A tile, partial or full, never changes: the same path always holds the same bytes.
        return Response(data, media_type="application/octet-stream",
                        headers={"Cache-Control": "public, max-age=31536000, immutable"})

    # Registered before /api/v1/log/checkpoint/{tree_size}, which would otherwise take "cosigned".
    @app.get("/api/v1/log/checkpoint/cosigned")
    def checkpoint_cosigned() -> Response:
        """The largest head witnesses co-signed, as its checkpoint note with every cosignature line.

        /checkpoint is the newest head, which no witness has seen yet most of the time: HISTOR
        pushes to its witnesses every 10 minutes and signs heads more often. A reader who wants a
        witnessed head — to prove an entry against it, or to watch for a split view — asks here,
        then for an inclusion proof at that size. The size is also in the Histor-Tree-Size header.
        """
        found = store.latest_cosigned()
        sth = store.sth(found[0]) if found else None
        if sth is None:
            raise HTTPException(status_code=404, detail="no head has been co-signed yet")
        return Response(_checkpoint(sth), media_type="text/plain; charset=utf-8",
                        headers={"Cache-Control": "no-cache", "Histor-Tree-Size": str(found[0]),
                                 "Histor-Witnesses": str(found[1])})

    @app.get("/api/v1/log/checkpoint/{tree_size}")
    def checkpoint_at(tree_size: int) -> Response:
        sth = store.sth(tree_size)
        if sth is None:
            raise HTTPException(status_code=404, detail="no signed tree head at that size")
        return Response(_checkpoint(sth), media_type="text/plain; charset=utf-8",
                        headers={"Cache-Control": "public, max-age=31536000, immutable"})

    @app.post("/api/v1/log/cosignatures")
    async def add_cosignatures(request: Request) -> dict[str, Any]:
        """Operator: store cosignature lines a witness returned for one of this log's heads.
        Lines are checked for shape only — a witness's key is the reader's to trust, not ours to
        vouch for — and a line for a size this log never signed is refused."""
        operator(request)
        body = await request.json()
        try:
            size = int(body["treeSize"])
            lines = [str(line) for line in body["lines"]]
        except (KeyError, TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail="body is {treeSize, lines}") from exc
        if store.sth(size) is None:
            raise HTTPException(status_code=404, detail="no signed tree head at that size")
        if len(lines) > 16:
            raise HTTPException(status_code=400, detail="at most 16 lines")
        parsed = []
        for line in lines:
            try:
                bare = line.rstrip("\n")
                parsed.append((parse_signature_line(bare).name, bare + "\n"))
            except NoteError:
                raise HTTPException(status_code=400, detail="bad signature line") from None
        return {"treeSize": size, "stored": store.store_cosignatures(size, parsed)}

    if services.witness is not None:
        app.include_router(witness_router(services.witness))

    @app.get("/api/v1/log/proof/inclusion")
    def inclusion(leaf_index: int = Query(..., ge=0), tree_size: int = Query(..., ge=1)) -> dict[str, Any]:
        if leaf_index >= tree_size:
            raise HTTPException(status_code=400, detail="leaf_index must be below tree_size")
        try:
            return {"leafIndex": leaf_index, "treeSize": tree_size, "proof": services.logbook.inclusion(leaf_index, tree_size)}
        except KeyError as exc:
            raise HTTPException(status_code=410, detail=LOST_NODE) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="request refused") from exc

    @app.get("/api/v1/log/proof/consistency")
    def consistency(first: int = Query(..., ge=1), second: int = Query(..., ge=1)) -> dict[str, Any]:
        if first > second:
            raise HTTPException(status_code=400, detail="first must not exceed second")
        try:
            return {"first": first, "second": second, "proof": services.logbook.consistency(first, second)}
        except KeyError as exc:
            raise HTTPException(status_code=410, detail=LOST_NODE) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="request refused") from exc

    @app.get("/api/v1/log/entries")
    def entries(start: int = Query(0, ge=0), end: int | None = Query(None, ge=1)) -> dict[str, Any]:
        stop = min(end if end is not None else start + 100, start + 1000)
        return {"start": start, "entries": [
            {**e, "methodShort": SHORT.get(e["method"], e["method"])} for e in store.entries(start, stop)
        ]}

    # -- check ----------------------------------------------------------------------

    async def read_json(request: Request, tool_list: bool = False) -> dict[str, Any]:
        raw = await read_bounded_body(request, MAX_CHECK_BYTES)
        # A body that can carry a tool list is read as mcp-tool-set-digest/1 section 12 reads one
        # (every level up to 512); every other body keeps the 128-level limit (untrusted.py).
        try:
            body = await run_in_threadpool(loads_cut if tool_list else loads_limited, raw or b"{}")
        except TooDeep as exc:
            raise HTTPException(status_code=400, detail=_client_detail(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="body is not JSON") from exc
        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="body must be a JSON object")
        return body

    def limit_key(request: Request) -> list[tuple[str, int]]:
        """The buckets a request counts against, each with its limit a minute.

        A hub routes every buyer's call from one address. Since the hubs name the buyer with an
        opaque ``X-AIMarket-Buyer`` id, each buyer gets the normal per-caller bucket, and all of
        one hub's traffic from one address shares a ceiling of ten of those.

        Both headers can be forged, so the FIRST bucket is always the bare address and is charged
        whatever the headers say. Rotating the hub or buyer value on every request mints a fresh
        sub-bucket each time — that used to mean no limit at all — but every one of those requests
        still lands in the same per-address bucket, capped at the hub ceiling.
        """
        ip = client_ip(request)
        hub = request.headers.get("x-aimarket-routing-hub", "").strip()[:200]
        if not hub:
            return [(ip, settings.check_rate_per_min)]
        buyer = "".join(c for c in request.headers.get("x-aimarket-buyer", "") if c.isalnum() or c == "-")[:64]
        buckets = [(ip, settings.check_rate_per_min * 10), (f"{ip}|{hub}", settings.check_rate_per_min * 10)]
        if buyer:
            buckets.append((f"{ip}|{hub}|{buyer}", settings.check_rate_per_min))
        return buckets

    def allow_all(kind: str, buckets: list[tuple[str, int]]) -> bool:
        # Every bucket must have room; checked narrowest-last so a refused buyer does not also
        # spend the shared ceiling for the others.
        return all(limiter.allow(f"{kind}:{key}", per_min, 60) for key, per_min in reversed(buckets))

    def run_check(body: dict[str, Any], who: list[tuple[str, int]], *, count_unlisted: bool = True) -> dict[str, Any]:
        """Synchronous on purpose: callers run it in the threadpool, never on the event loop.

        *count_unlisted* False keeps a lookup from writing anything: a GET stays a safe method, so
        a link a crawler follows cannot add a host to the operator's list of unlisted ones."""
        if not allow_all("check", who):
            raise HTTPException(status_code=429, detail="too many checks; slow down")
        addr = who[0][0]  # the bare address — always first, and not forgeable by a header
        key = who[-1][0]  # the narrowest identity: the buyer when a hub names one
        scan_rate = settings.check_scan_rate_per_hour

        def may_scan() -> bool:  # asked only when a fresh scan would actually run (audit F45)
            # The per-buyer budget, AND a per-address ceiling a rotated buyer id cannot escape: fresh
            # scans hold the site's only scan slot, so an unbounded caller would starve everyone.
            if scan_rate <= 0:
                return False
            if len(who) > 1 and not limiter.allow(f"scan:{key}", scan_rate, 3600):
                return False
            return limiter.allow(f"scan:{addr}", scan_rate * (10 if len(who) > 1 else 1), 3600)

        def may_contribute(target_id: str) -> bool:
            # One report per ADDRESS, target and day. The public count is a cross-client signal
            # ("some clients see a different set"); keyed on a forgeable buyer id, one caller could
            # mint any number of "clients" and fake or bury that signal for any server.
            return limiter.allow(f"report:{addr}:{target_id}", 1, 86400)

        def may_count_unlisted(host: str) -> bool:
            # Once per address, host and day: the count says how many callers asked, not how often one did.
            return count_unlisted and limiter.allow(f"unlisted:{addr}:{host}", 1, 86400)

        try:
            return services.checker.check(body, allow_scan=may_scan, may_contribute=may_contribute,
                                          may_count_unlisted=may_count_unlisted)
        except CheckError as exc:
            raise HTTPException(status_code=400, detail=_client_detail(exc)) from exc

    @app.post("/api/v1/check")
    async def check(request: Request) -> dict[str, Any]:
        body = await read_json(request, tool_list=True)
        return await run_in_threadpool(run_check, body, limit_key(request))

    CHECK_QUERY_FIELDS = ("endpoint", "url", "package", "name", "toolSetDigest")

    @app.get("/api/v1/fingerprints")
    def tool_fingerprints(request: Request) -> Response:
        """Tool fingerprints as a client library computes them, from HISTOR's record of a server
        (histor.fingerprint_profiles): a baseline for a client that pins tool definitions, taken by an
        outside observer. ``?endpoint=`` (or ``url``, ``package``, ``name``, ``id``), ``profile=ai-sdk``."""
        if not limiter.allow(f"fingerprints:{client_ip(request)}", 120, 60):
            raise HTTPException(status_code=429, detail="too many requests")
        params = request.query_params
        profile = params.get("profile") or fingerprint_profiles.PROFILE
        if profile != fingerprint_profiles.PROFILE:
            raise HTTPException(status_code=400, detail=f"unknown profile; this instance computes: {fingerprint_profiles.PROFILE}")
        subject = next((params[k] for k in ("id", "endpoint", "url", "package", "name") if params.get(k)), None)
        if subject is None or len(subject) > 2000 or "\x00" in subject:
            raise HTTPException(status_code=400, detail="name the server: endpoint=<url>, package=npm:<name> or pypi:<name>, name=<registry name> or id=<server id>")
        if params.get("id"):
            found = [store.target_with_extras(subject)]
        else:
            if params.get("package"):
                registry, _, pkg_name = subject.partition(":")
                subject = package_key(registry, pkg_name) or subject
            by_name = bool(params.get("name")) and not any(params.get(k) for k in ("endpoint", "url", "package"))
            rows = store.targets_by(name=subject) if by_name else store.targets_by(endpoint=subject)
            pick = next((r for r in rows if not r["delisted"]), rows[0] if rows else None)
            found = [store.target_with_extras(pick["id"])] if pick else [None]
        t = found[0]
        if t is None:
            raise HTTPException(status_code=404, detail="HISTOR has no record of this server")
        answer: dict[str, Any] = {
            "type": "histor.fingerprints/v1", "profile": profile, "checkedAgainst": fingerprint_profiles.CHECKED_AGAINST,
            "target": {"id": t["id"], "name": t["name"], "endpoint": t["endpoint"], "page": f"{settings.public_base}/s/{t['id']}"},
            "observed": {"lastObserved": t["last_ok"], "toolSetDigest": t["current_toolset"],
                         "toolSetUnchangedSince": t["unchanged_since"], "toolExtrasDigest": t["current_extras"],
                         "toolCount": t["current_count"]},
        }
        entries = store.get_blob(t["current_toolset"], "toolset") if t["current_toolset"] else None
        if not isinstance(entries, list):
            answer |= {"tools": None, "note": "HISTOR has not recorded a tool set for this server (see lastStatus on its page)."}
        else:
            extras = {"tools": {}} if t["current_extras"] == "" else _json_or_none(t["extras_body"])
            answer |= fingerprint_profiles.from_record(entries, extras if isinstance(extras, dict) else None)
            answer["note"] = ("What an unauthenticated read from HISTOR's address returned at lastObserved, hashed the way the "
                              "profile's library hashes it. A server can answer another client differently. The profile does not "
                              "cover annotations (other than title), outputSchema or _meta: compare toolExtrasDigest for those.")
        return JSONResponse(answer, headers={"Cache-Control": "public, max-age=60"})

    @app.get("/api/v1/check")
    async def check_by_query(request: Request) -> Response:
        """The same lookup from a query string, for links, browsers and one-line clients.

        Outside callers asked ``GET /api/v1/check?url=…`` and ``?endpoint=…`` and got 405, and
        people who followed a link to /api/v1/check got 405 too (2026-10-27..11-08 logs). A tool
        list does not fit a URL, so a GET compares a ``toolSetDigest`` or reports what HISTOR
        observed; a GET writes nothing (no contribution, no unlisted-host count). A browser that
        names no server is sent to the form."""
        params = request.query_params
        body: dict[str, Any] = {k: params[k] for k in CHECK_QUERY_FIELDS if params.get(k)}
        if not body and "text/html" in request.headers.get("accept", ""):
            return RedirectResponse("/check", status_code=303)
        if "toolSetDigest" in body:
            # base64: a link that forgot to percent-encode it arrives with '+' read as a space,
            # and a digest never holds a space, so reading it back is lossless.
            body["toolSetDigest"] = body["toolSetDigest"].replace(" ", "+")
        who = limit_key(request)
        result = await run_in_threadpool(lambda: run_check(body, who, count_unlisted=False))
        return JSONResponse(result, headers={"Cache-Control": "no-store"})

    # -- the receipts log (histor.receipts) --------------------------------------------
    # Submissions authenticate themselves: every anchor is signed by its issuer, and only the
    # issuers the operator listed are accepted. Reads are public, like the label log's.
    receipts_log = services.receipts

    def require_receipts() -> Any:
        if receipts_log is None:
            raise HTTPException(status_code=404, detail="this instance has no receipts log")
        return receipts_log

    @app.post("/api/v1/receipts/anchors")
    async def receipt_anchors(request: Request) -> dict[str, Any]:
        log = require_receipts()
        if not log.open:
            raise HTTPException(status_code=503, detail="the receipts log accepts no issuers on this instance")
        if not limiter.allow(f"anchors:{client_ip(request)}", 120, 60):
            raise HTTPException(status_code=429, detail="too many anchor submissions")
        body = await read_json(request)
        try:
            results = await run_in_threadpool(log.submit, body.get("anchors"))
        except AnchorRefused as exc:
            raise HTTPException(status_code=400, detail=_client_detail(exc)) from exc
        return {"results": results, "sth": log.latest_sth()}

    @app.get("/api/v1/receipts/sth")
    def receipts_latest_sth() -> dict[str, Any]:
        sth = require_receipts().latest_sth()
        if sth is None:
            raise HTTPException(status_code=404, detail="the receipts log is empty")
        return sth

    @app.get("/api/v1/receipts/sth/{tree_size}")
    def receipts_sth_at(tree_size: int) -> dict[str, Any]:
        sth = require_receipts().sth(tree_size)
        if sth is None:
            raise HTTPException(status_code=404, detail="no signed tree head at that size")
        return sth

    @app.get("/api/v1/receipts/proof")
    def receipt_proof(digest: str = Query(..., min_length=51, max_length=51),
                      tree_size: int | None = Query(None, ge=1)) -> dict[str, Any]:
        # A digest is base64: links that forgot to percent-encode it arrive with '+' read as
        # a space. A space is never part of a digest, so reading it back as '+' is lossless.
        digest = digest.replace(" ", "+")
        try:
            proof = require_receipts().proof(digest, tree_size)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="request refused") from exc
        if proof is None:
            raise HTTPException(status_code=404, detail="no anchor for that receipt digest")
        return proof

    @app.get("/api/v1/receipts/proof/consistency")
    def receipts_consistency(first: int = Query(..., ge=1), second: int = Query(..., ge=1)) -> dict[str, Any]:
        if first > second:
            raise HTTPException(status_code=400, detail="first must not exceed second")
        try:
            return {"first": first, "second": second, "proof": require_receipts().consistency(first, second)}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="request refused") from exc

    # -- badge ----------------------------------------------------------------------

    @app.get("/badge/{target_id}.svg")
    def badge_svg(target_id: str) -> Response:
        return Response(badge.render(store.target(target_id)), media_type="image/svg+xml",
                        headers={"Cache-Control": "public, max-age=3600"})

    # -- live README badges ----------------------------------------------------------
    # JSON keeps the shields.io endpoint shape. ``.svg`` is what the README embeds: GitHub's
    # image proxy times out fetching shields.io and caches that failure as an empty box.

    def _shield(label: str, message: str, color: str) -> JSONResponse:
        return JSONResponse({"schemaVersion": 1, "label": label, "message": message, "color": color},
                            headers={"Cache-Control": "public, max-age=300"})

    def _readme_badge(name: str) -> tuple[str, str, str] | None:
        if name == "live":
            return "live", "up", "2f9e77"
        if name == "log":
            sth = store.latest_sth()
            return "labels in log", f"{sth['treeSize']:,}" if sth else "0", "5fe3ff"
        if name == "pinned":
            return "tool sets pinned", f"{store.target_counts()['pinned']:,}", "3a7bd5"
        if name == "changes":
            return "changes · 7d", f"{store.count_changes_since(_ago(7)):,}", "c98a1b"
        if name == "sth":
            sth = store.latest_sth()
            if not sth:
                return "signed tree head", "none yet", "6b7280"
            then = datetime.strptime(sth["timestamp"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
            hours = (datetime.now(UTC) - then).total_seconds() / 3600
            age = f"{hours:.0f}h ago" if hours < 48 else f"{hours / 24:.0f}d ago"
            # A head older than two crawl intervals means the crawler stopped: say so in the colour.
            stale = settings.crawl_interval_s and hours * 3600 > 2 * settings.crawl_interval_s
            return "signed tree head", age, "c98a1b" if stale else "2f9e77"
        return None

    @app.get("/api/v1/badges/{name}")
    def shield(name: str) -> Response:
        """Live README numbers. ``/api/v1/badges/log.svg`` is the image; without ``.svg`` it is JSON."""
        svg = name.endswith(".svg")
        parts = _readme_badge(name[:-4] if svg else name)
        if parts is None:
            raise HTTPException(status_code=404, detail="unknown badge")
        label, message, color = parts
        if svg:
            return Response(badge.shield_svg(label, message, color), media_type="image/svg+xml",
                            headers={"Cache-Control": "public, max-age=300"})
        return _shield(label, message, color)

    # -- operator -------------------------------------------------------------------

    @app.post("/api/v1/admin/crawl")
    def admin_crawl(request: Request, include_remote: bool = True) -> JSONResponse:
        operator(request)
        started = crawl_in_background(services, include_remote=include_remote)
        return JSONResponse({"started": started, "runningSince": services.crawler.running_since},
                            status_code=202 if started else 409)

    @app.get("/api/v1/admin/unlisted")
    def admin_unlisted(request: Request, days: int = Query(7, ge=1, le=90),
                       limit: int = Query(100, ge=1, le=1000)) -> dict[str, Any]:
        """Hosts /check was asked about that HISTOR does not list, most asked first. Operator only:
        even a host name can say which company runs which server."""
        operator(request)
        since = (datetime.now(UTC) - timedelta(days=days - 1)).strftime("%Y-%m-%d")
        return {"since": since, "hosts": services.store.unlisted_queries(since, limit)}

    # -- federation peer -------------------------------------------------------------

    signed_cache: dict[str, tuple[float, dict[str, Any]]] = {}
    signed_lock = threading.Lock()

    def cached_signed(name: str, max_age_s: float, build) -> dict[str, Any]:
        """ML-DSA-65 is pure Python and holds the GIL for ~0.1-0.3 s: signing the discovery documents
        on every anonymous GET let one client starve the process, crawler included (audit F06)."""
        now = time.monotonic()
        with signed_lock:
            hit = signed_cache.get(name)
            if hit and now - hit[0] < max_age_s:
                return hit[1]
            document = build()
            signed_cache[name] = (now, document)
            return document

    @app.get("/.well-known/ai-market.json")
    def well_known() -> Response:
        # Static for the life of the process: signed once.
        return JSONResponse(cached_signed("well-known", float("inf"), build_well_known),
                            headers={"Cache-Control": "public, max-age=300"})

    def build_well_known() -> dict[str, Any]:
        document: dict[str, Any] = {
            "protocol": "aimarket/2",
            "protocol_versions": ["v2"],
            "name": "HISTOR",
            "hub_url": settings.public_base,
            "signer_public_key": services.provider.public_key_b64,
            "manifest_url": f"{settings.public_base}/ai-market/v2/manifest",
            "mcp_endpoint": f"{settings.public_base}/ai-market/v2/invoke",
            "provider_pubkey": services.provider.public_key_b64,
            "capabilities": [c["capability_id"] for c in CAPS],
            "capabilities_count": len(CAPS),
            "categories": ["mcp-security", "transparency-log", "tool-definitions", "awr", "mtl"],
            "issuer_did": services.key.did,
        }
        document["signature"] = services.provider.sign_object(document)
        return document

    def manifest_tools() -> list[dict[str, Any]]:
        return [{
            **cap,
            "product_id": PRODUCT_ID,
            "invoke_url": f"{settings.public_base}/ai-market/v2/invoke",
            "publisher_id": "histor",
            "provider_pubkey": services.provider.public_key_b64,
            "category": "mcp-security",
            "output_schema": {"type": "object"},
        } for cap in CAPS]

    @app.get("/ai-market/v2/manifest")
    def manifest() -> Response:
        # Re-signed at most every ten minutes; a hub accepts a manifest for a week.
        return JSONResponse(cached_signed("manifest", 600, build_manifest), headers={"Cache-Control": "public, max-age=300"})

    def build_manifest() -> dict[str, Any]:
        tools = manifest_tools()
        document: dict[str, Any] = {
            "protocol": "aimarket/2",
            "protocol_version": "v2",
            "name": "HISTOR",
            "hub_url": settings.public_base,
            "total_capabilities": len(tools),
            "capabilities_count": len(tools),
            "generated_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "tools": tools,
            "by_hub": {},
        }
        document["signature"] = services.provider.sign_manifest(document)
        return document

    @app.get("/ai-market/v2/search")
    def search(q: str = "") -> dict[str, Any]:
        needle = q.lower().strip()
        tools = [t for t in manifest_tools() if not needle or needle in t["capability_id"] or needle in t["description"].lower()]
        return {"total": len(tools), "tools": tools}

    def receipt(result: dict[str, Any], capability_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        rec = {
            "nonce": "0x" + secrets.token_hex(16),
            "product_id": PRODUCT_ID,
            "capability_id": capability_id,
            "price_usd": 0.0,
            "timestamp": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "success": 1,
            "latency_ms": 0,
        }
        rec["signature"] = services.provider.sign_hub_receipt(rec)
        return {
            "ok": True,
            "result": result,
            "provider_pubkey": services.provider.public_key_b64,
            "receipt": rec,
            "signature": services.provider.sign_result(result, capability_id=capability_id, product_id=PRODUCT_ID,
                                                       input_payload=payload),
        }

    def compact_change(c: dict[str, Any]) -> dict[str, Any]:
        """A change as a hub buyer needs it: bounded size, the full diff one link away."""
        s = c["summary"]
        return {
            "id": c["id"], "server": c["name"], "endpoint": c["endpoint"], "observedAt": c["observed_at"],
            "added": s["added"][:20], "removed": s["removed"][:20],
            "modified": [m["tool"] for m in s["modified"][:20]],
            "newAddresses": s.get("newAddresses", [])[:20],
            "newAddressesTotal": s.get("newAddressesTotal", len(s.get("newAddresses", []))),
            "newShortLinks": diffing.changed_short_links(s),
            "detail": s.get("detail"), "label": c.get("label_id"),
            "page": f"{settings.public_base}/s/{c['target_id']}",
        }

    def do_invoke(payload: dict[str, Any], who: list[tuple[str, int]]) -> dict[str, Any]:
        cap = str(payload.get("capability_id") or "")
        inner = payload.get("input") if isinstance(payload.get("input"), dict) else payload
        if cap == "histor.check@v1":
            return receipt(run_check(inner, who), cap, inner)
        if not allow_all("invoke", who):
            raise HTTPException(status_code=429, detail="too many calls; slow down")
        if cap == "histor.server@v1":
            endpoint, name = inner.get("endpoint"), inner.get("name")
            for value in (endpoint, name):
                if value is not None and (not isinstance(value, str) or "\x00" in value or len(value) > 2000):
                    raise HTTPException(status_code=400, detail="endpoint and name must be strings")
            candidates = store.targets_by(endpoint=endpoint) if endpoint else store.targets_by(name=name or "")
            if not candidates:
                raise HTTPException(status_code=404, detail="unknown server")
            preds = store.predecessor_servers([t["id"] for t in candidates[:10]])
            return receipt({"servers": [target_summary(t, preds.get(t["id"])) for t in candidates[:10]]}, cap, inner)
        if cap == "histor.changes@v1":
            limit = inner.get("limit") if isinstance(inner.get("limit"), int) else 20
            return receipt({"changes": [compact_change(c) for c in store.changes(limit=max(1, min(limit, 50)))]},
                           cap, inner)
        raise HTTPException(status_code=404, detail="unknown capability")

    @app.post("/ai-market/v2/invoke")
    async def invoke(request: Request) -> dict[str, Any]:
        payload = await read_json(request, tool_list=True)
        # Digesting, the WARDEN subprocess and the ML-DSA receipt signature all block: threadpool.
        return await run_in_threadpool(do_invoke, payload, limit_key(request))

    # -- HISTOR Watch for teams (histor.watch_paid) ---------------------------------------

    def bearer(request: Request) -> str:
        value = request.headers.get("authorization", "")
        return value[7:].strip() if value[:7].lower() == "bearer " else ""

    def watch_call(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except watch_paid.NotFound:
            raise HTTPException(status_code=404, detail="no such subscription, or that is not its token") from None
        except watch_paid.WatchError as exc:
            raise HTTPException(status_code=400, detail=_client_detail(exc)) from None
        except watch_paid.Unavailable as exc:
            raise HTTPException(status_code=503, detail=_client_detail(exc)) from None

    def watch_limit(request: Request, bucket: str, limit: int, window_s: float) -> None:
        if not limiter.allow(f"watch-{bucket}:{client_ip(request)}", limit, window_s):
            raise HTTPException(status_code=429, detail="too many requests; try again later")

    @app.get("/api/v1/watch/plan")
    def watch_plan() -> dict[str, Any]:
        return watch_paid.plan(settings)

    @app.post("/api/v1/watch/subscriptions", status_code=201)
    async def watch_open(request: Request) -> dict[str, Any]:
        watch_limit(request, "open", 10, 3600)
        body = await read_json(request)
        return await run_in_threadpool(watch_call, watch_paid.open_subscription, store, settings,
                                       watch=body.get("watch"), url=body.get("url"), stripe=services.stripe)

    @app.get("/api/v1/watch/subscriptions/{sub_id}")
    def watch_view(sub_id: str, request: Request) -> dict[str, Any]:
        watch_limit(request, "view", 120, 60)
        return watch_call(watch_paid.view, store, settings, sub_id, bearer(request), stripe=services.stripe)

    @app.post("/api/v1/watch/subscriptions/{sub_id}/renew")
    def watch_renew(sub_id: str, request: Request) -> dict[str, Any]:
        watch_limit(request, "open", 10, 3600)
        return watch_call(watch_paid.renew, store, settings, sub_id, bearer(request), stripe=services.stripe)

    @app.put("/api/v1/watch/subscriptions/{sub_id}/servers")
    async def watch_servers(sub_id: str, request: Request) -> dict[str, Any]:
        watch_limit(request, "view", 120, 60)
        body = await read_json(request)
        token = bearer(request)
        await run_in_threadpool(watch_call, watch_paid.set_servers, store, sub_id, token, body.get("watch"))
        return await run_in_threadpool(watch_call, watch_paid.view, store, settings, sub_id, token, stripe=services.stripe)

    @app.post("/api/v1/watch/subscriptions/{sub_id}/test")
    def watch_test(sub_id: str, request: Request) -> dict[str, Any]:
        watch_limit(request, "test", 3, 60)
        return watch_call(watch_paid.send_test, store, settings, sub_id, bearer(request))

    @app.post("/api/v1/watch/stripe", include_in_schema=False)
    async def watch_stripe(request: Request) -> dict[str, Any]:
        if not settings.stripe_webhook_secret:
            raise HTTPException(status_code=404, detail="card payment is not configured")
        payload = await read_bounded_body(request, 1_000_000)
        try:
            return await run_in_threadpool(watch_paid.handle_event, store, settings, payload,
                                           request.headers.get("stripe-signature", ""), stripe=services.stripe)
        except watch_paid.Refused as exc:
            raise HTTPException(status_code=400, detail=_client_detail(exc)) from None
        except watch_paid.Unavailable as exc:
            # 5xx: Stripe retries the event, by when the reversal can be matched.
            raise HTTPException(status_code=503, detail=_client_detail(exc)) from None

    return app
