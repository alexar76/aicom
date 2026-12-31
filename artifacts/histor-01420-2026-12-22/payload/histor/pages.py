"""Pages beside the desk, rendered whole on the server: who declares their tool sets and whose signed
statement checks out, one page per publisher namespace, and the week in numbers.

Each is plain HTML inside ``#view`` (the tags ``app._safe_view_html`` allows), built from the store, and
the same for a reader with scripts off, a search engine and a link preview. Facts only: a declaration that
agrees with a reading says what was declared and what was read on which day. HISTOR never calls a server safe.

The functions here take rows and return ``Page`` values; ``app`` owns the routes, the shell and the cache.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from html import escape
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from histor.signed_declaration import PASSED

NAMESPACE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,199}")
WEEK = re.compile(r"(\d{4})-W(\d{2})")
PUBLISHER_ROWS = 300
OWN_NAMESPACES = ("dev.modelmarket", "io.github.alexar76")   # HISTOR's operator publishes these itself


@dataclass(frozen=True)
class Page:
    title: str
    description: str
    html: str


def _t(value: Any, limit: int = 200) -> str:
    text = str(value if value is not None else "")
    return escape(text if len(text) <= limit else text[:limit].rstrip() + " …", quote=True)


def _n(value: int) -> str:
    return f"{int(value):,}"


def _day(value: Any) -> str:
    return _t(str(value)[:10]) if value else "—"


def namespace_of(name: str) -> str:
    """The publisher part of a registry name: ``ai.example/server`` → ``ai.example``."""
    return name.split("/", 1)[0] if "/" in name else name


def _server_link(row: dict[str, Any]) -> str:
    return f'<a href="/s/{_t(row["id"])}">{_t(row.get("title") or row["name"])}</a>'


# ── declarations ─────────────────────────────────────────────────────────────────────────────────

def _statement(row: dict[str, Any]) -> dict[str, Any]:
    try:
        doc = json.loads(row.get("statement") or "{}")
    except ValueError:
        return {}
    return doc if isinstance(doc, dict) else {}


def verified_rows(signed: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The signed statements whose last check passed, each with whether its contract digest is the tool set
    HISTOR reads at that server now."""
    out = []
    for row in signed:
        statement = _statement(row)
        if statement.get("state") not in PASSED:
            continue
        in_force = statement.get("inForce") if isinstance(statement.get("inForce"), dict) else {}
        digests = in_force.get("toolSetDigest") if isinstance(in_force.get("toolSetDigest"), dict) else {}
        key = in_force.get("key") if isinstance(in_force.get("key"), dict) else {}
        declared = digests.get("contract")
        read_at, issued = row.get("last_ok"), in_force.get("issuedAt")
        out.append({**row, "checkedAt": statement.get("checkedAt"), "format": in_force.get("format"),
                    "statementVersion": in_force.get("version"), "issuedAt": issued,
                    "keyDomain": key.get("domain"), "keyAlg": key.get("alg"), "declared": declared,
                    "agrees": bool(declared) and declared == row.get("current_toolset"),
                    # A read older than the statement compares the new statement with the old door: HISTOR re-reads
                    # such a door at once (crawler.recheck_differing_doors) and says so until it has.
                    "observedAt": read_at,
                    "readBeforeStatement": bool(read_at and issued and str(read_at) < str(issued))})
    return out


def declared_page(signed: list[dict[str, Any]], declared: list[dict[str, Any]], now: str) -> Page:
    verified = verified_rows(signed)
    signed_ids = {row["id"] for row in verified}
    plain = [row for row in declared if row["id"] not in signed_ids]
    publishers = sorted({namespace_of(row["name"]) for row in verified})
    agreeing = sum(1 for row in verified if row["agrees"])
    out = ['<div class="detail"><div class="desk-entry"><h2 class="desk-heading">Publishers who declare their tool sets</h2>',
           '<p class="muted">A publisher can say in its MCP registry entry which tool set its server serves, and sign that '
           "statement with the key of its domain. HISTOR reads the entry, checks the signature where there is one, and sets "
           "the declared digest beside the digest of the list it reads from the server itself. This page lists both, "
           f"as of {_t(now)}. It is a record of what was declared and what was read. It does not say a server is safe.</p>",
           '<div class="cta"><a class="btn btn-primary" href="/api/v1/declared">The same list as JSON</a>'
           '<a class="btn btn-ghost" href="https://github.com/alexar76/histor/blob/main/docs/api.md#declared-tool-sets">'
           "How to declare a tool set</a></div></div>"]
    out.append(f'<h3 class="block-h">Signed statements that verify: {_n(len(verified))} servers of '
               f'{_n(len(publishers))} publisher{"" if len(publishers) == 1 else "s"}</h3>')
    if verified:
        ours = sum(1 for row in verified if namespace_of(row["name"]) in OWN_NAMESPACES)
        out.append(f'<p class="muted">For {_n(agreeing)} of them the signed contract digest is the tool set HISTOR reads now. '
                   + (f"{_n(ours)} of the {_n(len(verified))} are servers of HISTOR's own operator and are marked. " if ours else "")
                   + "Checked each hour: the file the entry points at, its hash, the name, version and remotes, and the "
                   "signature under the key published at the domain.</p>")
        for publisher in publishers:
            rows = [row for row in verified if namespace_of(row["name"]) == publisher]
            domain = next((row["keyDomain"] for row in rows if row["keyDomain"]), None)
            own = " · published by HISTOR's operator" if publisher in OWN_NAMESPACES else ""
            out.append(f'<article class="tool"><h3 class="tn"><a href="/p/{_t(publisher)}">{_t(publisher)}</a></h3>'
                       f'<p class="mono muted">{_n(len(rows))} server{"" if len(rows) == 1 else "s"}'
                       + (f" · key at {_t(domain)}" if domain else "") + own + "</p><ul>")
            for row in rows:
                verdict = ("agrees with the tool set HISTOR reads" if row["agrees"] else
                           "HISTOR's reading predates this statement; a new reading is queued"
                           if row.get("readBeforeStatement") else
                           "differs from the tool set HISTOR reads" if row.get("current_toolset") else
                           "HISTOR has no reading of this server to compare with")
                if row.get("observedAt"):
                    verdict += f" (read {_day(row['observedAt'])})"
                out.append(f"<li>{_server_link(row)} — version {_t(row['statementVersion'] or row.get('version') or '—')}, "
                           f"{_t(row['format'] or 'signed statement')}, checked {_day(row['checkedAt'])}: {verdict}</li>")
            out.append("</ul></article>")
    else:
        out.append('<p class="empty">No signed statement verifies at the moment.</p>')
    plain_agree = sum(1 for row in plain if row["agrees"])
    plain_publishers = sorted({namespace_of(row["name"]) for row in plain})
    out.append(f'<h3 class="block-h">Declared without a signature: {_n(len(plain))} servers of '
               f'{_n(len(plain_publishers))} publisher{"" if len(plain_publishers) == 1 else "s"}</h3>')
    if plain:
        out.append(f'<p class="muted">The digest stands in the registry entry or in a file it names. For {_n(plain_agree)} '
                   "of these servers a declared set is the one HISTOR reads now.</p><ul>")
        for publisher in plain_publishers:
            rows = [row for row in plain if namespace_of(row["name"]) == publisher]
            agree = sum(1 for row in rows if row["agrees"])
            own = " (published by HISTOR's operator)" if publisher in OWN_NAMESPACES else ""
            out.append(f'<li><a href="/p/{_t(publisher)}">{_t(publisher)}</a>{own} — {_n(len(rows))} '
                       f'server{"" if len(rows) == 1 else "s"}, {_n(agree)} agreeing with HISTOR\'s reading</li>')
        out.append("</ul>")
    else:
        out.append('<p class="empty">None.</p>')
    out.append("</div>")
    outside = [row for row in verified if namespace_of(row["name"]) not in OWN_NAMESPACES]
    description = (f"{len(verified)} MCP servers of {len(publishers)} publishers carry a signed tool-set statement that "
                   f"verifies ({len(outside)} of them not HISTOR's own); {agreeing} agree with what HISTOR reads. "
                   f"{len(plain)} more declare a digest without a signature.")
    return Page("Publishers who declare their MCP tool sets · HISTOR", description, "".join(out))


def declared_json(signed: list[dict[str, Any]], declared: list[dict[str, Any]], now: str) -> dict[str, Any]:
    verified = verified_rows(signed)
    signed_ids = {row["id"] for row in verified}
    return {
        "type": "histor.declared-index/v1", "generatedAt": now,
        "signed": [{"id": r["id"], "name": r["name"], "endpoint": r["endpoint"], "version": r["statementVersion"],
                    "format": r["format"], "keyDomain": r["keyDomain"], "checkedAt": r["checkedAt"],
                    "declaredToolSetDigest": r["declared"], "observedToolSetDigest": r.get("current_toolset"),
                    "agrees": r["agrees"], "observedAt": r.get("observedAt"), "issuedAt": r.get("issuedAt"),
                    "readBeforeStatement": r.get("readBeforeStatement", False), "statement": r["url"]}
                   for r in verified],
        "unsigned": [{"id": r["id"], "name": r["name"], "endpoint": r["endpoint"], "sets": int(r["sets"]),
                      "observedToolSetDigest": r.get("current_toolset"), "agrees": bool(r["agrees"]),
                      "since": r["since"]} for r in declared if r["id"] not in signed_ids],
    }


# ── one publisher ────────────────────────────────────────────────────────────────────────────────

def publisher_page(namespace: str, rows: list[dict[str, Any]], total: int, declared_ids: set[str],
                   verified_ids: set[str]) -> Page:
    read = [row for row in rows if row.get("current_toolset")]
    changed = sum(1 for row in rows if int(row.get("changes") or 0) > 0)
    out = [f'<div class="detail"><div class="desk-entry"><h2 class="desk-heading">MCP servers published as {_t(namespace)}</h2>',
           f'<p class="muted">{_n(total)} entr{"y" if total == 1 else "ies"} of the official MCP registry under this name are '
           f"listed in HISTOR. It has read the tool definitions of {_n(len(read))}"
           + (f" of the {_n(len(rows))} shown here" if total > len(rows) else "")
           + f"; {_n(changed)} changed them at least once since the first reading. A change is a date and a diff, "
             "not an accusation.</p>"]
    if namespace in OWN_NAMESPACES:
        out.append("<p class=\"muted\">These are published by HISTOR's operator.</p>")
    out.append(f'<div class="cta"><a class="btn btn-ghost" href="/servers?q={_t(namespace)}">Search these in the index</a>'
               '<a class="btn btn-ghost" href="/declared">Who declares their tool sets</a></div></div><ul class="prerender-tools">')
    for row in rows:
        if row.get("current_toolset"):
            state = (f"{_n(row['current_count'] or 0)} tools, read {_day(row['last_ok'])}, "
                     + (f"{_n(row['changes'])} change{'s' if int(row['changes']) != 1 else ''}, unchanged since {_day(row['unchanged_since'])}"
                        if int(row.get("changes") or 0) else f"unchanged since first read {_day(row['first_pinned'])}"))
        else:
            state = f"no tool set on record ({_t(row.get('last_status') or 'not attempted')})"
        marks = ("; signed declaration verifies" if row["id"] in verified_ids else
                 "; declares its tool set" if row["id"] in declared_ids else "")
        out.append(f"<li>{_server_link(row)} <code>{_t(row['endpoint'], 120)}</code> — {state}{marks}</li>")
    out.append("</ul>")
    if total > len(rows):
        out.append(f'<p class="faint">The first {_n(len(rows))} by name. The index has all {_n(total)}.</p>')
    out.append("</div>")
    description = (f"{total} MCP registry entries under {namespace}: HISTOR has read the tool definitions of {len(read)}, "
                   f"and {changed} changed them at least once.")
    return Page(f"{namespace}: MCP servers and their tool definitions · HISTOR", description, "".join(out))


# ── servers for Chinese readers ─────────────────────────────────────────────────────────────────

CHINESE_ROWS = 300


def chinese_page(rows: list[dict[str, Any]], total: int) -> Page:
    """/zh: servers meant for Chinese readers (histor.audience), in Chinese, each linked to its Chinese server page.
    Baidu sends Chinese readers to HISTOR; until 2026-12-21 they saw the same list as everyone else."""
    read = [row for row in rows if row.get("current_toolset")]
    changed = sum(1 for row in rows if int(row.get("changes") or 0) > 0)
    shown = f"（本页列出其中 {_n(len(rows))} 个）" if total > len(rows) else ""
    out = ['<div class="detail"><div class="desk-entry"><h2 class="desk-heading">面向中文用户的 MCP 服务器</h2>',
           f'<p class="muted">HISTOR 收录的官方 MCP 注册表条目中，有 {_n(total)} 个面向中文用户：注册表中的标题或说明含有中文，'
           f"或者服务地址位于 .cn 域名下{shown}。HISTOR 已读取其中 {_n(len(read))} 个的工具定义，"
           f"其中 {_n(changed)} 个在首次读取后至少改动过一次。改动只是一个日期和一份差异，并不代表指控；"
           "HISTOR 不会断言任何服务器是安全的。</p>",
           '<div class="cta"><a class="btn btn-ghost" href="/servers?lang=zh">在索引中搜索全部服务器</a>'
           '<a class="btn btn-ghost" href="/check?lang=zh">核对你本地的工具定义</a></div></div><ul class="prerender-tools">']
    for row in rows:
        if row.get("current_toolset"):
            changes = int(row.get("changes") or 0)
            state = (f"{_n(row['current_count'] or 0)} 个工具，{_day(row['last_ok'])} 读取，"
                     + (f"改动 {_n(changes)} 次，自 {_day(row['unchanged_since'])} 起未变" if changes
                        else f"自首次读取（{_day(row['first_pinned'])}）以来未变"))
        else:
            state = f"暂无工具集记录（{_t(row.get('last_status') or 'not attempted')}）"
        link = f'<a href="/s/{_t(row["id"])}?lang=zh">{_t(row.get("title") or row["name"])}</a>'
        out.append(f"<li>{link} <code>{_t(row['endpoint'], 120)}</code> — {state}</li>")
    out.append("</ul>")
    if total > len(rows):
        out.append(f'<p class="faint">按是否已读取工具定义、最近一次读取是否成功和名称排序的前 {_n(len(rows))} 个；'
                   f"索引中共有 {_n(total)} 个。</p>")
    out.append("</div>")
    description = (f"{total} 个面向中文用户的 MCP 服务器：HISTOR 已读取其中 {len(read)} 个的工具定义，"
                   f"{changed} 个至少改动过一次。")
    return Page("面向中文用户的 MCP 服务器与工具定义记录 · HISTOR", description, "".join(out))


def publisher_namespaces(names: list[str], at_least: int = 2) -> list[tuple[str, int]]:
    """Namespaces with at least *at_least* servers HISTOR has read: a page of one server repeats that server's
    own page, so those stay out of the sitemap."""
    counts: dict[str, int] = {}
    for name in names:
        if "/" in name:
            ns = namespace_of(name)
            if NAMESPACE.fullmatch(ns):
                counts[ns] = counts.get(ns, 0) + 1
    return sorted(((ns, n) for ns, n in counts.items() if n >= at_least), key=lambda kv: (-kv[1], kv[0]))


# ── the week in numbers ──────────────────────────────────────────────────────────────────────────

def week_bounds(slug: str) -> tuple[str, str] | None:
    """``2026-W48`` → its Monday 00:00 UTC and the next one, as the log writes times."""
    m = WEEK.fullmatch(slug)
    if not m:
        return None
    try:
        monday = date.fromisocalendar(int(m[1]), int(m[2]), 1)
    except ValueError:
        return None
    stamp = "%Y-%m-%dT00:00:00Z"
    return monday.strftime(stamp), (monday + timedelta(days=7)).strftime(stamp)


def week_slug(day: date) -> str:
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02d}"


def last_complete_week(now: datetime) -> str:
    return week_slug((now.astimezone(UTC) - timedelta(days=7)).date())


def previous_weeks(slug: str, count: int) -> list[str]:
    start, _ = week_bounds(slug) or ("", "")
    monday = datetime.strptime(start, "%Y-%m-%dT%H:%M:%SZ").date()
    return [week_slug(monday - timedelta(days=7 * i)) for i in range(count)]


def week_sentence(slug: str, n: dict[str, Any]) -> str:
    return (f"In week {slug} HISTOR recorded {_n(n['changes'])} tool-definition changes at {_n(n['serversChanged'])} "
            f"MCP servers; {_n(n['serversChangedWithoutVersionChange'])} of those servers changed with no version "
            f"moving. {_n(n['firstRead'])} servers were read for the first time.")


def week_page(slug: str, n: dict[str, Any], *, complete: bool, earlier: list[str], later: str | None) -> Page:
    start, end = n["from"][:10], (datetime.strptime(n["until"], "%Y-%m-%dT%H:%M:%SZ") - timedelta(days=1)).strftime("%Y-%m-%d")
    facts = (
        ("Tool-definition changes recorded", n["changes"]),
        ("Servers that changed their tool definitions", n["serversChanged"]),
        ("… of them with no version moving", n["serversChangedWithoutVersionChange"]),
        ("Servers listed for the first time", n["firstListed"]),
        ("Servers read for the first time", n["firstRead"]),
        ("Changes outside the digested fields (annotations, titles, icons)", n["extrasChanges"]),
        ("Servers with such changes", n["serversWithExtrasChanges"]),
    )
    out = [f'<div class="detail"><div class="desk-entry"><h2 class="desk-heading">MCP tool definitions, week {_t(slug)}</h2>',
           f'<p class="mono muted">{_t(start)} to {_t(end)}, UTC'
           + ("" if complete else " — this week is not over; the numbers are those recorded so far") + "</p>",
           f"<p>{_t(week_sentence(slug, n), 600)}</p>",
           '<div class="cta"><a class="btn btn-primary" type="application/atom+xml" href="/weekly/feed.xml">Follow the weekly numbers (Atom)</a>'
           f'<a class="btn btn-ghost" href="/api/v1/weekly/{_t(slug)}">This week as JSON</a>'
           '<a class="btn btn-ghost" href="/changes">Every change</a></div></div>',
           '<dl class="facts">' + "".join(f'<div class="fact"><dt class="k">{_t(k)}</dt><dd class="v">{_n(v)}</dd></div>'
                                           for k, v in facts) + "</dl>",
           '<p class="muted">Each number is a count of records in the public log for those seven days. "No version moving" '
           "means that none of the versions HISTOR knows for the server — its registry entry, its package, what the server "
           "reports — differed before and after the change. A change is a date and a diff, not an accusation.</p>"]
    if n["mostChanged"]:
        out.append('<h3 class="block-h">Servers with the most changes this week</h3><ul class="prerender-tools">')
        out += [f"<li>{_server_link(row)} <code>{_t(row['name'], 120)}</code> — {_n(row['changes'])} "
                f"change{'s' if row['changes'] != 1 else ''}</li>" for row in n["mostChanged"]]
        out.append("</ul>")
    links = [f'<a href="/weekly/{_t(s)}">{_t(s)}</a>' for s in earlier]
    out.append('<p class="faint">' + (f'Next: <a href="/weekly/{_t(later)}">{_t(later)}</a>. ' if later else "")
               + ("Earlier weeks: " + ", ".join(links) + "." if links else "") + "</p></div>")
    return Page(f"MCP tool definitions, week {slug}: {_n(n['serversChanged'])} servers changed · HISTOR",
                week_sentence(slug, n), "".join(out))


def week_feed(base: str, weeks: list[tuple[str, dict[str, Any]]]) -> str:
    """Atom: one entry per finished week, newest first. An entry never changes once its week is over."""
    entries = []
    for slug, n in weeks:
        url = f"{base}/weekly/{slug}"
        entries.append(
            f"<entry><id>{xml_escape(url)}</id><title>MCP tool definitions, week {xml_escape(slug)}: "
            f"{_n(n['serversChanged'])} servers changed</title><updated>{xml_escape(n['until'])}</updated>"
            f'<link rel="alternate" type="text/html" href="{xml_escape(url)}"/>'
            f"<summary>{xml_escape(week_sentence(slug, n))}</summary></entry>")
    updated = weeks[0][1]["until"] if weeks else datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return ('<?xml version="1.0" encoding="UTF-8"?><feed xmlns="http://www.w3.org/2005/Atom">'
            f"<id>{xml_escape(base)}/weekly/feed.xml</id><title>HISTOR: MCP tool definitions, week by week</title>"
            f"<updated>{xml_escape(updated)}</updated><author><name>HISTOR</name></author>"
            f'<link rel="self" type="application/atom+xml" href="{xml_escape(base)}/weekly/feed.xml"/>'
            f'<link rel="alternate" type="text/html" href="{xml_escape(base)}/weekly"/>' + "".join(entries) + "</feed>")


# ── structured data for a server page ────────────────────────────────────────────────────────────

def server_jsonld(t: dict[str, Any], base: str) -> str:
    """schema.org for /s/<id>: the page, the server as software, and the publisher's page as its breadcrumb.
    Returned ready for a <script type="application/ld+json">: "<" cannot end the element."""
    url = f"{base}/s/{t['id']}"
    namespace = namespace_of(t["name"])
    software: dict[str, Any] = {"@type": "SoftwareApplication", "name": t.get("title") or t["name"],
                                "identifier": t["name"], "applicationCategory": "Model Context Protocol server"}
    if t.get("description"):
        software["description"] = str(t["description"])[:500]
    if t.get("version"):
        software["softwareVersion"] = str(t["version"])
    if str(t.get("endpoint") or "").startswith("https://"):
        software["url"] = t["endpoint"]
    page: dict[str, Any] = {"@context": "https://schema.org", "@type": "WebPage", "@id": url, "url": url,
                            "isPartOf": {"@id": f"{base}/#site"}, "about": software}
    if t.get("last_ok"):
        page["dateModified"] = t["last_ok"]
    if "/" in t["name"] and NAMESPACE.fullmatch(namespace):
        page["breadcrumb"] = {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Servers", "item": f"{base}/servers"},
            {"@type": "ListItem", "position": 2, "name": namespace, "item": f"{base}/p/{namespace}"},
            {"@type": "ListItem", "position": 3, "name": t.get("title") or t["name"], "item": url}]}
    return json.dumps(page, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
