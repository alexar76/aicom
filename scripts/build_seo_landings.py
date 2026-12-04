#!/usr/bin/env python3
"""Build SEO landing pages into ecosystem-landing/ for modeldev + GitHub Pages.

Outputs:
  ecosystem-landing/learn/          — course hub + per-course landings
  ecosystem-landing/oracles/        — oracle hub + 17 oracle landings
  ecosystem-landing/guides/         — guides hub + answer pages from specs
  ecosystem-landing/encyclopedia/   — encyclopedia mirror with injected meta
  ecosystem-landing/shared/seo.css  — copied stylesheet
  ecosystem-landing/shared/learn.js — learn-hub galaxy + filters
  ecosystem-landing/sitemap.xml
  ecosystem-landing/robots.txt

Usage:
  python3 scripts/build_seo_landings.py
  SEO_BASE_URL=https://alexar76.github.io/aicom python3 scripts/build_seo_landings.py
"""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
import textwrap
import unicodedata
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from xml.dom import minidom

ROOT = Path(__file__).resolve().parents[1]
SEO_ROOT = ROOT / "seo-landings"
OUT_ROOT = ROOT / "ecosystem-landing"
ORACLES_TS = ROOT / "oracles" / "frontend" / "src" / "oracles.ts"
CATALOG = ROOT / "courses" / "catalog.yaml"
# Factory Pages tree strips courses/ (aimarket-courses satellite) — keep a slim
# mirror so /learn/ still builds on alexar76.github.io/aicom.
SEO_COURSES = SEO_ROOT / "data" / "courses.yaml"
ENCYCLOPEDIA_SRC = ROOT / "docs" / "encyclopedia"
I18N_PATH = SEO_ROOT / "data" / "i18n.yaml"

# Supported languages. English is served at the site root (x-default); every other
# language is served under a "/{lang}" path prefix. English is always the fallback.
LANGS = ["en", "ru", "es", "fr", "zh"]

# English source-of-truth for the fixed chrome strings. i18n.yaml supplies the
# ru/es/fr/zh renderings; anything missing there falls back to this table so the
# build never breaks on a partial translation.
_EN_UI: dict[str, str] = {
    "nav_home": "Home",
    "nav_learn": "Learn",
    "nav_school": "School",
    "nav_oracles": "Oracles",
    "nav_guides": "Guides",
    "nav_encyclopedia": "Encyclopedia",
    "nav_key": "Get a key",
    "foot_ecosystem": "AICOM ecosystem",
    "foot_knowledge_base": "Knowledge base",
    "foot_courses_portal": "Courses portal",
    "foot_oracles_live": "Live oracles",
    "oracle_eyebrow": "Verifiable oracle",
    "oracle_tests": "tests",
    "oracle_ppc": "pay-per-call",
    "oracle_live_demo": "Live demo ↗",
    "oracle_how_to_call": "How to call ↗",
    "oracle_umbral": "UMBRAL cockpit ↗",
    "oracle_mathematics": "Mathematics",
    "oracle_capabilities": "Capabilities",
    "oracle_related": "Related",
    "th_id": "ID",
    "th_price": "Price",
    "th_output": "Output",
    "oracle_hub_eyebrow": "×17 · signed · verify offline",
    "oracle_hub_h1": "The oracle constellation",
    "oracle_hub_lede": (
        "Seventeen math oracles sell verifiable computation — not trust-me APIs. "
        "Discover via Hub or MCP, pay in USDC micropayments, verify every proof yourself. "
        "Physical IoT (GAIA live relays) is a separate third class on the same Hub."
    ),
    "oracle_hub_live_portal": "Live portal ↗",
    "oracle_hub_quickstart": "Quick-start guide",
    "oracle_hub_all": "All oracles",
    "oracle_hub_gaia_title": "Also on the Hub — GAIA physical oracles",
    "oracle_hub_gaia_lede": (
        "Live attested relays: Open-Meteo weather/AQ, UK grid carbon, USGS quakes, "
        "NOAA tides (+ sim fleet). Same discover → channel → invoke loop as the math family."
    ),
    "oracle_hub_gaia_cta": "GAIA live ↗",
    "course_academy": "AIMarket Academy",
    "course_open_full": "Open full course ↗",
    "course_read_guide": "Read the step-by-step guide",
    "course_guide_markdown": "Download Markdown",
    "course_back_catalog": "Back to the course",
    "course_browse_guides": "Browse guides",
    "course_labs_colab": "Labs and Colab ↗",
    "course_source_github": "Source on GitHub",
    "course_what_you_build": "What you build",
    "course_labs_para": (
        "Hands-on Python labs with local implementations, fixtures, or live checks where indicated. "
        "Includes graded exercises, Colab notebooks, and a certificate."
    ),
    "course_also_explore": "Also explore",
    "course_dev_guides": "Developer guides",
    "course_verifiable_oracles": "Verifiable oracles",
    "chip_modules": "modules",
    "chip_labs": "labs",
    "course_hub_eyebrow": "{n} academies · EN / RU / ES / FR / ZH · Colab",
    "course_hub_h1": "Learn the agent economy hands-on",
    "course_hub_lede": (
        "Python courses on GAIA/ATLAS sensors, Hub federation, hybrid signatures (PQC), "
        "oracles, MCP security, payment rails, and 3D visualization. "
        "Practice locally before trying the documented live checks."
    ),
    "course_hub_full_portal": "Full course portal ↗",
    "course_hub_school_clips": "School · 5-min clips",
    "course_hub_all": "All courses",
    "course_hub_tracks": "{n} academies · four tracks",
    "course_hub_filter_all": "All tracks",
    "course_hub_filter_builder": "Agent builder",
    "course_hub_filter_security": "Security & crypto",
    "course_hub_filter_physical": "Physical world",
    "course_hub_filter_proofs": "Trust & proofs",
    "course_hub_track_builder": "Track · Agent builder",
    "course_hub_track_security": "Track · Security & crypto",
    "course_hub_track_physical": "Track · Physical world",
    "course_hub_track_proofs": "Track · Trust & proofs",
    "course_hub_meta_desc": (
        "{n} hands-on Python academies on the live AIMarket ecosystem — GAIA/ATLAS "
        "sensors, Hub federation, hybrid signatures (PQC), verifiable randomness, "
        "agent economy, MCP security, and trust math."
    ),
    "course_hub_stat_academies": "academies",
    "course_hub_stat_tracks": "tracks",
    "course_hub_stat_langs": "langs",
    "langs_chip": "EN / RU / ES / FR / ZH",
    "guide_eyebrow": "Developer guide",
    "guide_related": "Related",
    "guide_hub_eyebrow": "Specs · quickstarts · checklists",
    "guide_hub_h1": "Developer guides",
    "guide_hub_lede": (
        "Answer pages for the queries agents and integrators actually search — discover, "
        "call, verify, and monetize capabilities on the open protocol."
    ),
}

_I18N_CACHE: dict[str, Any] | None = None


def _load_i18n() -> dict[str, Any]:
    """Load seo-landings/data/i18n.yaml (optional). English fallback if absent/broken."""
    global _I18N_CACHE
    if _I18N_CACHE is not None:
        return _I18N_CACHE
    data: dict[str, Any] = {}
    if I18N_PATH.is_file():
        try:
            loaded = _load_yaml(I18N_PATH)
            if isinstance(loaded, dict):
                data = loaded
        except SystemExit:
            raise
        except Exception:
            data = {}
    _I18N_CACHE = data
    return data


def _lang_prefix(lang: str) -> str:
    """URL/path prefix for a language ('' for en, '/ru' for ru, …)."""
    return "" if lang == "en" else f"/{lang}"


def _out_dir(lang: str) -> Path:
    """Output root for a language (OUT_ROOT for en, OUT_ROOT/ru for ru, …)."""
    return OUT_ROOT if lang == "en" else OUT_ROOT / lang


def _link(base: str, lang: str, path: str) -> str:
    """Internal absolute link that stays within the current language."""
    return f"{base}{_lang_prefix(lang)}{path}"


_MODELDEV_ORIGIN = "https://modeldev.modelmarket.dev"
_ECOSYSTEM_ORIGIN = "https://ecosystem.modelmarket.dev"
_PAGES_MIRROR = "https://alexar76.github.io/aicom"


def _copy_canonical_origin(cfg: dict[str, Any]) -> str:
    """Course, oracle, guide and encyclopedia copies canonicalise to modeldev.

    ``SEO_BASE_URL`` is only where the files are linked and where CSS is loaded.
    The GitHub Pages workflow sets that to alexar76.github.io so /aicom/ assets
    resolve; it must not become the canonical host.
    """
    return str(cfg.get("default_base_url") or _MODELDEV_ORIGIN).rstrip("/")


def _root_canonical_origin(link_base: str) -> str:
    """The tree root is the ecosystem atlas, including when built for Pages."""
    if link_base.rstrip("/") == _PAGES_MIRROR:
        return _ECOSYSTEM_ORIGIN
    return link_base.rstrip("/")


def _canonical_link(cfg: dict[str, Any], lang: str, path: str) -> str:
    return _link(_copy_canonical_origin(cfg), lang, path)


def _ui(lang: str):
    """Return a getter U(key) → localized chrome string with English fallback."""
    table = _load_i18n().get("ui", {})
    loc = table.get(lang, {}) if isinstance(table, dict) else {}
    if not isinstance(loc, dict):
        loc = {}

    def U(key: str) -> str:
        val = loc.get(key)
        if val:
            return str(val)
        return _EN_UI.get(key, "")

    return U


def _tr(section: str, key: str, lang: str, field: str, default: str) -> str:
    """Translate a data field (oracle/course/guide). English → return default."""
    if lang == "en":
        return default
    sect = _load_i18n().get(section, {})
    if not isinstance(sect, dict):
        return default
    entry = sect.get(key, {})
    if not isinstance(entry, dict):
        return default
    loc = entry.get(lang, {})
    if not isinstance(loc, dict):
        return default
    val = loc.get(field)
    return str(val) if val else default


def _load_yaml(path: Path) -> dict[str, Any]:
    try:
        import yaml  # type: ignore
    except ImportError as exc:
        raise SystemExit("PyYAML required: pip install pyyaml") from exc
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _load_config() -> dict[str, Any]:
    return _load_yaml(SEO_ROOT / "seo.config.yaml")


def _base_url(cfg: dict[str, Any], override: str | None) -> str:
    raw = override or __import__("os").environ.get("SEO_BASE_URL") or cfg.get("default_base_url")
    return str(raw).rstrip("/")


def _parse_oracles_ts() -> list[dict[str, Any]]:
    if not ORACLES_TS.is_file():
        return []
    text = ORACLES_TS.read_text(encoding="utf-8")
    block = text.split("export const ORACLES", 1)[-1]
    block = block.split("export const oracleBySlug", 1)[0]
    oracles: list[dict[str, Any]] = []
    for chunk in re.split(r"\n  \{", block):
        if 'slug: "' not in chunk:
            continue
        slug = re.search(r'slug:\s*"([^"]+)"', chunk)
        name = re.search(r'name:\s*"([^"]+)"', chunk)
        accent = re.search(r'accent:\s*"([^"]+)"', chunk)
        skill = re.search(r'skill:\s*"([^"]+)"', chunk)
        if not slug or not name:
            continue
        blurb_m = re.search(r"blurb:\s*\n\s*\"([^\"]+)\"", chunk, re.DOTALL)
        if not blurb_m:
            blurb_m = re.search(r'blurb:\s*"([^"]+)"', chunk)
        math_m = re.search(r"math:\s*\n\s*\"([^\"]+)\"", chunk, re.DOTALL)
        if not math_m:
            math_m = re.search(r'math:\s*"([^"]+)"', chunk)
        caps: list[dict[str, str]] = []
        for cap in re.finditer(
            r'\{\s*id:\s*"([^"]+)"\s*,\s*price:\s*"([^"]+)"\s*,\s*what:\s*"([^"]+)"\s*\}',
            chunk,
        ):
            caps.append({"id": cap.group(1), "price": cap.group(2), "what": cap.group(3)})
        tests_m = re.search(r"tests:\s*(\d+)", chunk)
        cockpit_m = re.search(r'cockpitUrl:\s*"([^"]+)"', chunk)
        oracles.append(
            {
                "slug": slug.group(1),
                "name": name.group(1),
                "accent": accent.group(1) if accent else "#38e0ff",
                "skill": skill.group(1) if skill else "",
                "blurb": (blurb_m.group(1) if blurb_m else "").replace("\n      ", " "),
                "math": (math_m.group(1) if math_m else "").replace("\n      ", " "),
                "caps": caps,
                "tests": int(tests_m.group(1)) if tests_m else 0,
                "cockpit_url": cockpit_m.group(1) if cockpit_m else None,
            }
        )
    if not oracles:
        return []
    if len(oracles) < 17 and ORACLES_TS.is_file():
        # Trimmed mirrors may ship a partial oracles tree — still publish what we parsed.
        pass
    return oracles


def _oracle_keywords(o: dict[str, Any]) -> list[str]:
    base = [o["name"].lower(), o["slug"], "verifiable oracle", "AIMarket", "agent oracle"]
    skill = o.get("skill", "")
    for token in re.split(r"[\s—–-]+", skill):
        t = token.strip().lower()
        if len(t) > 3 and t not in base:
            base.append(t)
    return base[:12]


# Satellite folders are published as their own GitHub repos; a guide sourced from one
# must link into that repo, not into a monorepo path that the mirror strips.
# Longest prefix wins (plugins/aimarket-oracle-gateway/ before plugins/).
_SATELLITE_BLOB: list[tuple[str, str]] = [
    ("plugins/aimarket-oracle-gateway/", "aimarket-oracle-gateway/blob/main/"),
    ("plugins/", "aimarket-plugins/blob/main/plugins/"),
    ("apps/pulse-terminal/", "pulse-terminal/blob/main/"),
    ("desktop-integrations/", "aimarket-desktop/blob/main/"),
    ("aimarket-sdks/", "aimarket-sdks/blob/main/"),
    ("aimarket-agent/", "aimarket-agent/blob/main/"),
    ("aimarket-bridges/", "aimarket-bridges/blob/main/"),
    ("aimarket-hub/", "aimarket-hub/blob/main/"),
    ("aimarket-protocol/", "aimarket-protocol/blob/main/"),
    ("aimarket-widget/", "aimarket-widget/blob/main/"),
    ("ai-service-mesh/", "ai-service-mesh/blob/main/"),
    ("alien-monitor/", "alien-monitor/blob/main/"),
    ("oracles/", "oracles/blob/main/"),
    ("lottery/", "lottery/blob/main/"),
    ("argus/", "argus/blob/main/"),
    ("acex/", "acex/blob/main/"),
]


def _source_link(src_rel: str, target: str) -> str | None:
    """Repo-relative link in a guide source → absolute GitHub URL, or None to keep as-is.

    Guides are rendered into a static site, where the source markdown's relative links
    (../onchain-journal.md, ./whitepaper/en.md) point at nothing. Resolve them against
    the source file and send them to the repo that actually publishes that path.
    """
    path, _, anchor = target.partition("#")
    if not path:
        return None
    resolved = (ROOT / src_rel).parent / path
    try:
        rel = resolved.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return None
    if not resolved.exists():
        return None
    for prefix, blob in _SATELLITE_BLOB:
        if rel.startswith(prefix):
            rel_in_repo = rel[len(prefix):] if not blob.endswith(prefix) else rel
            url = f"https://github.com/alexar76/{blob}{rel_in_repo}"
            break
    else:
        url = f"https://github.com/alexar76/aicom/blob/main/{rel}"
    return f"{url}#{anchor}" if anchor else url


def _md_to_html(md: str, src_rel: str | None = None) -> str:
    """Lightweight markdown → HTML (no external deps).

    `src_rel` is the repo-relative path of the markdown source; when given, relative
    links are absolutised against the repo that publishes them (see `_source_link`).
    """
    lines = md.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    i = 0
    in_code = False
    code_buf: list[str] = []
    list_buf: list[str] = []
    list_type: str | None = None

    def flush_list() -> None:
        nonlocal list_buf, list_type
        if not list_buf:
            return
        tag = "ol" if list_type == "ol" else "ul"
        out.append(f"<{tag}>")
        for item in list_buf:
            out.append(f"<li>{item}</li>")
        out.append(f"</{tag}>")
        list_buf = []
        list_type = None

    def _raw(url: str) -> str:
        """A GitHub /blob/ URL serves an HTML page — an <img> needs the raw bytes."""
        return url.replace("https://github.com/", "https://raw.githubusercontent.com/", 1).replace(
            "/blob/", "/", 1
        ) if url.startswith("https://github.com/") and "/blob/" in url else url

    def _href(target: str) -> str:
        if src_rel and not re.match(r"^(?:https?:|mailto:|#|/)", target):
            rewritten = _source_link(src_rel, target)
            if rewritten:
                target = rewritten
        return html.escape(target, quote=True)

    def inline(s: str) -> str:
        s = html.escape(s, quote=False)
        s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
        # Images before links — otherwise ![alt](src) leaves a stray "!" before an <a>.
        # alt is already escaped by the html.escape() above; escaping it again yields &amp;amp;.
        s = re.sub(
            r"!\[([^\]]*)\]\(([^)]+)\)",
            lambda m: f'<img src="{_raw(_href(m.group(2)))}" alt="{m.group(1).replace(chr(34), "&quot;")}" loading="lazy">',
            s,
        )
        s = re.sub(
            r"\[([^\]]+)\]\(([^)]+)\)",
            lambda m: f'<a href="{_href(m.group(2))}">{m.group(1)}</a>',
            s,
        )
        return s

    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            flush_list()
            if in_code:
                out.append("<pre><code>" + html.escape("\n".join(code_buf)) + "</code></pre>")
                code_buf = []
                in_code = False
            else:
                in_code = True
            i += 1
            continue
        if in_code:
            code_buf.append(line)
            i += 1
            continue
        if not line.strip():
            flush_list()
            i += 1
            continue
        if line.startswith("# "):
            flush_list()
            out.append(f"<h2>{inline(line[2:].strip())}</h2>")
        elif line.startswith("## "):
            flush_list()
            out.append(f"<h2>{inline(line[3:].strip())}</h2>")
        elif line.startswith("### "):
            flush_list()
            out.append(f"<h3>{inline(line[4:].strip())}</h3>")
        elif re.match(r"^[-*] ", line):
            if list_type not in (None, "ul"):
                flush_list()
            list_type = "ul"
            list_buf.append(inline(line[2:].strip()))
        elif re.match(r"^\d+\.\s", line):
            if list_type not in (None, "ol"):
                flush_list()
            list_type = "ol"
            list_buf.append(inline(re.sub(r"^\d+\.\s*", "", line).strip()))
        elif line.startswith("|") and "|" in line[1:]:
            flush_list()
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.match(r"^[-:]+$", c.replace(" ", "")) for c in row):
                    rows.append(row)
                i += 1
            if rows:
                out.append("<table>")
                out.append("<thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in rows[0]) + "</tr></thead>")
                out.append("<tbody>")
                for row in rows[1:]:
                    out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>")
                out.append("</tbody></table>")
            continue
        elif line.startswith(">"):
            flush_list()
            # A hard-wrapped blockquote is one quote, not one per source line:
            # gather the run, and treat a bare ">" as a paragraph break inside it.
            quote: list[list[str]] = [[]]
            while i < len(lines) and lines[i].startswith(">"):
                text = lines[i].lstrip(">").strip()
                if text:
                    quote[-1].append(text)
                elif quote[-1]:
                    quote.append([])
                i += 1
            paragraphs = "".join(f"<p>{inline(' '.join(part))}</p>" for part in quote if part)
            out.append(f"<blockquote>{paragraphs}</blockquote>")
            continue
        else:
            flush_list()
            # Same for prose: consecutive lines are one paragraph, so a source
            # file wrapped at 100 columns does not render as a stack of stubs.
            paragraph: list[str] = []
            while i < len(lines):
                candidate = lines[i]
                if not candidate.strip() or candidate.startswith((">", "#", "|", "```")):
                    break
                if re.match(r"^\s*(?:[-*+]\s|\d+[.)]\s)", candidate):
                    break
                paragraph.append(candidate.strip())
                i += 1
            if not paragraph:
                # The break conditions are broader than the branches above (a
                # "+ " bullet reaches this else), so always consume one line —
                # an empty paragraph here would spin forever.
                paragraph.append(lines[i].strip())
                i += 1
            out.append(f"<p>{inline(' '.join(paragraph))}</p>")
            continue
        i += 1
    flush_list()
    if in_code and code_buf:
        out.append("<pre><code>" + html.escape("\n".join(code_buf)) + "</code></pre>")
    return "\n".join(out)


def _nav_html(base: str, current: str, lang: str = "en") -> str:
    U = _ui(lang)
    prefix = _lang_prefix(lang)
    links = [
        ("/", U("nav_home")),
        ("/school/", U("nav_school")),
        ("/learn/", U("nav_learn")),
        ("/oracles/", U("nav_oracles")),
        ("/guides/", U("nav_guides")),
        ("/encyclopedia/", U("nav_encyclopedia")),
    ]
    key_href = "https://modelmarket.dev/start" + ("" if lang == "en" else f"?lang={lang}")
    items = []
    for href, label in links:
        # The encyclopedia keeps its own per-language mirror (en/ru/es/fr/zh
        # subdirs) rather than the "/{lang}" prefix scheme, so link to its
        # language subpath directly; everything else stays within-language.
        if href == "/encyclopedia/":
            full_href = f"{base}/encyclopedia/{lang}/" if lang != "en" else f"{base}/encyclopedia/"
        else:
            full_href = f"{base}{prefix}{href}"
        cur = ' aria-current="page"' if current == href.rstrip("/") or current == href else ""
        items.append(f'<a href="{html.escape(full_href)}"{cur}>{html.escape(label)}</a>')
    return (
        f'<nav class="topnav"><div class="wrap row">'
        f'<a class="brand" href="{html.escape(base + prefix + "/")}"><span>AICOM</span> · {html.escape(U("nav_learn"))}</a>'
        f'<div class="nav-links">{"".join(items)}'
        # A learner who finishes a lesson takes the next step on the hub: a key for their agent.
        f'<a class="nav-cta nav-key" href="{html.escape(key_href)}">{html.escape(U("nav_key"))}</a>'
        f'<a class="nav-cta" href="https://github.com/alexar76/aicom" rel="noopener">GitHub</a>'
        f"</div></div></nav>"
    )


def _meta_head(
    *,
    base: str,
    path: str,
    lang: str = "en",
    title: str,
    description: str,
    keywords: list[str] | None = None,
    og_type: str = "website",
    json_ld: dict[str, Any] | None = None,
    cfg: dict[str, Any],
    include_seo_css: bool = True,
    hreflang: bool = True,
) -> str:
    # For hreflang pages, `path` is the canonical (en) path and the current lang's
    # URL carries the "/{lang}" prefix. For non-hreflang pages (encyclopedia) the
    # `path` already encodes its language, so it is used verbatim.
    # `base` is the link origin (Pages or modeldev). Canonical and og:url always
    # name the modeldev copy, so a Pages build does not canonicalise itself.
    canon = _copy_canonical_origin(cfg)
    url = f"{canon}{_lang_prefix(lang)}{path}" if hreflang else f"{canon}{path}"
    kw = ", ".join(keywords) if keywords else ""
    og_image = cfg.get("brand", {}).get("og_image", "")
    ld = ""
    if json_ld:
        ld = f'<script type="application/ld+json">{json.dumps(json_ld, ensure_ascii=False)}</script>'
    kw_meta = f'<meta name="keywords" content="{html.escape(kw)}" />' if kw else ""
    alt_links = ""
    if hreflang:
        rows = [
            f'<link rel="alternate" hreflang="{l}" href="{html.escape(canon + _lang_prefix(l) + path)}" />'
            for l in LANGS
        ]
        rows.append(
            f'<link rel="alternate" hreflang="x-default" href="{html.escape(canon + path)}" />'
        )
        alt_links = "\n".join(rows)
    css_link = (
        f'<link rel="stylesheet" href="{html.escape(base)}/shared/seo.css?v=3" />'
        if include_seo_css
        else ""
    )
    return textwrap.dedent(
        f"""\
        <meta charset="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <title>{html.escape(title)}</title>
        <meta name="description" content="{html.escape(description)}" />
        {kw_meta}
        <link rel="canonical" href="{html.escape(url)}" />
        {alt_links}
        <meta property="og:type" content="{html.escape(og_type)}" />
        <meta property="og:title" content="{html.escape(title)}" />
        <meta property="og:description" content="{html.escape(description)}" />
        <meta property="og:url" content="{html.escape(url)}" />
        <meta property="og:image" content="{html.escape(og_image)}" />
        <meta name="twitter:card" content="summary_large_image" />
        <meta name="twitter:title" content="{html.escape(title)}" />
        <meta name="twitter:description" content="{html.escape(description)}" />
        {css_link}
        {ld}
        """
    )


def _head(
    *,
    base: str,
    path: str,
    lang: str = "en",
    title: str,
    description: str,
    keywords: list[str] | None = None,
    og_type: str = "website",
    json_ld: dict[str, Any] | None = None,
    cfg: dict[str, Any],
) -> str:
    return _meta_head(
        base=base,
        path=path,
        lang=lang,
        title=title,
        description=description,
        keywords=keywords,
        og_type=og_type,
        json_ld=json_ld,
        cfg=cfg,
        include_seo_css=True,
        hreflang=True,
    )


def _page_shell(
    *,
    base: str,
    path: str,
    lang: str = "en",
    title: str,
    description: str,
    body: str,
    nav_current: str,
    keywords: list[str] | None = None,
    og_type: str = "website",
    json_ld: dict[str, Any] | None = None,
    cfg: dict[str, Any],
    body_class: str = "",
    extra_head: str = "",
    extra_foot: str = "",
    hide_bg_glow: bool = False,
) -> str:
    foot = cfg.get("external", {})
    U = _ui(lang)
    body_attrs = f' class="{html.escape(body_class)}"' if body_class else ""
    glow = "" if hide_bg_glow else '<div class="bg-glow"></div>\n'
    return (
        f'<!DOCTYPE html>\n<html lang="{html.escape(lang)}">\n<head>\n'
        + _head(
            base=base,
            path=path,
            lang=lang,
            title=title,
            description=description,
            keywords=keywords,
            og_type=og_type,
            json_ld=json_ld,
            cfg=cfg,
        )
        + (f"\n{extra_head}" if extra_head else "")
        + f"\n</head>\n<body{body_attrs}>\n{glow}"
        + _nav_html(base, nav_current, lang)
        + body
        + f'\n<footer class="site-foot wrap"><p>{html.escape(U("foot_ecosystem"))} · '
        f'<a href="{html.escape(foot.get("knowledge_base", ""))}">{html.escape(U("foot_knowledge_base"))}</a> · '
        f'<a href="{html.escape(foot.get("courses_portal", ""))}">{html.escape(U("foot_courses_portal"))}</a> · '
        f'<a href="{html.escape(foot.get("oracles_live", ""))}">{html.escape(U("foot_oracles_live"))}</a></p></footer>\n'
        + extra_foot
        + "</body>\n</html>\n"
    )


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _load_courses() -> list[dict[str, Any]]:
    catalog_by_folder: dict[str, dict[str, Any]] = {}
    for path in (CATALOG, SEO_COURSES):
        if not path.is_file():
            continue
        data = _load_yaml(path)
        for c in data.get("courses") or []:
            folder = c.get("folder")
            if folder:
                # Prefer monorepo catalog / course.config over SEO mirror when both exist.
                catalog_by_folder.setdefault(str(folder), dict(c))

    courses_root = ROOT / "courses"
    out: list[dict[str, Any]] = []
    if courses_root.is_dir():
        for course_dir in sorted(courses_root.iterdir()):
            if not course_dir.is_dir() or not course_dir.name.endswith("-course"):
                continue
            folder = course_dir.name
            base_meta = dict(catalog_by_folder.pop(folder, {}) or {})
            base_meta.setdefault("folder", folder)
            cfg_path = course_dir / "course.config.json"
            if cfg_path.is_file():
                base_meta.update(json.loads(cfg_path.read_text(encoding="utf-8")))
            if not base_meta.get("title"):
                base_meta["title"] = folder.replace("-", " ").title()
            out.append(base_meta)

    # Factory Pages: no courses/ tree — emit SEO mirror entries.
    for folder in sorted(catalog_by_folder):
        base_meta = dict(catalog_by_folder[folder])
        base_meta.setdefault("folder", folder)
        if not base_meta.get("title"):
            base_meta["title"] = folder.replace("-", " ").title()
        out.append(base_meta)
    return out


# Learn-hub tracks (keep in sync with courses/_tooling/build_monorepo_pages.py).
LEARN_TRACKS: list[tuple[str, str, str, list[str]]] = [
    (
        "builder",
        "course_hub_track_builder",
        "🚀",
        [
            "orchestration-course",
            "agent-economy-course",
            "ai-factory-course",
            "federation-peer-hubs-course",
        ],
    ),
    (
        "security",
        "course_hub_track_security",
        "🛡️",
        [
            "mcp-security-course",
            "pqc-hybrid-signing-course",
            "verifiable-randomness-course",
            "smart-contracts-course",
        ],
    ),
    (
        "physical",
        "course_hub_track_physical",
        "🌍",
        [
            "gaia-atlas-sensors-course",
            "3d-data-viz-course",
            "physics-inspired-computing-course",
        ],
    ),
    (
        "proofs",
        "course_hub_track_proofs",
        "✓",
        [
            "mathematics-of-trust-course",
            "optimization-with-proofs-course",
            "verifiable-randomness-course",
            "pqc-hybrid-signing-course",
        ],
    ),
]

COURSE_ICONS: dict[str, str] = {
    "orchestration-course": "🎓",
    "verifiable-randomness-course": "🎲",
    "mcp-security-course": "🛡️",
    "agent-economy-course": "💰",
    "3d-data-viz-course": "👽",
    "physics-inspired-computing-course": "⚛️",
    "mathematics-of-trust-course": "📐",
    "optimization-with-proofs-course": "✓",
    "smart-contracts-course": "⛓️",
    "ai-factory-course": "🏭",
    "gaia-atlas-sensors-course": "📡",
    "federation-peer-hubs-course": "🔗",
    "pqc-hybrid-signing-course": "🔐",
}


def _fmt(template: str, **kwargs: Any) -> str:
    try:
        return template.format(**kwargs)
    except (KeyError, ValueError, IndexError):
        return template


def _course_guide_sources(folder: str) -> dict[str, Path]:
    docs = ROOT / "courses" / folder / "docs"
    sources = {
        lang: docs / ("step-by-step.md" if lang == "en" else f"step-by-step.{lang}.md")
        for lang in LANGS
    }
    # The trimmed factory checkout only has the course catalogue.
    return sources if all(source.is_file() for source in sources.values()) else {}


def _course_guide_body(base: str, source: str, guide_path: str, source_locales: dict[str, str]) -> str:
    from markdown_it import MarkdownIt

    parser = MarkdownIt("commonmark", {"html": False}).enable("table")
    env: dict[str, Any] = {}
    tokens = parser.parse(source, env)
    used_ids: set[str] = set()
    for index, token in enumerate(tokens):
        if token.type == "heading_open":
            heading = "".join(child.content for child in tokens[index + 1].children or ()
                              if child.type in {"text", "code_inline", "image"})
            slug = "".join(
                "-" if char == " " else char
                for char in heading.lower().strip()
                if char in "_- " or unicodedata.category(char)[0] in "LMN"
            )
            heading_id, serial = slug or "section", 0
            while heading_id in used_ids:
                serial += 1
                heading_id = f"{slug or 'section'}-{serial}"
            token.attrSet("id", heading_id)
            used_ids.add(heading_id)
        for child in token.children or ():
            if child.type != "link_open":
                continue
            href = urlsplit(child.attrGet("href") or "")
            target_lang = source_locales.get(href.path.removeprefix("./"))
            if target_lang and not (href.scheme or href.netloc):
                path = _link(base, target_lang, guide_path)
                child.attrSet("href", path + ("#" + href.fragment if href.fragment else ""))
    return parser.renderer.render(tokens, parser.options, env)


def _write_course_guide(
    base: str, cfg: dict[str, Any], lang: str, course_path: str,
    title: str, description: str, sources: dict[str, Path],
) -> None:
    path = course_path + "guide/"
    source = sources[lang].read_text(encoding="utf-8")
    U = _ui(lang)
    languages = " ".join(
        f'<a class="btn" href="{html.escape(_link(base, locale, path))}" lang="{locale}" hreflang="{locale}" '
        f'{"aria-current=page" if locale == lang else ""}>{locale.upper()}</a>'
        for locale in LANGS
    )
    rendered = _course_guide_body(base, source, path, {item.name: loc for loc, item in sources.items()})
    body = (
        '<main class="wrap article course-guide">'
        '<div class="hero-cta">'
        f'<a class="btn" href="../">{html.escape(U("course_back_catalog"))}</a>'
        f'<a class="btn" href="step-by-step.md" download>{html.escape(U("course_guide_markdown"))}</a>'
        "</div>"
        f'<nav class="hero-cta course-guide-languages" aria-label="{html.escape(U("langs_chip"))}">{languages}</nav>'
        f'<div class="prose">{rendered}</div></main>'
    )
    output = _out_dir(lang) / path.strip("/")
    _write(output / "index.html", _page_shell(
        base=base, path=path, lang=lang, title=f"{title} · {U('course_read_guide')}",
        description=description[:300], body=body, nav_current="/learn", og_type="article", cfg=cfg,
    ))
    _write(output / "step-by-step.md", source)


def _build_learn(base: str, cfg: dict[str, Any]) -> list[tuple[str, str]]:
    courses = _load_courses()
    if not courses:
        return []
    by_folder = {c["folder"]: c for c in courses if c.get("folder")}
    guide_sources = {folder: _course_guide_sources(folder) for folder in by_folder}
    has_guides = any(guide_sources.values())
    ext = cfg.get("external", {})
    n = len(courses)
    # Canonical (en) sitemap paths, emitted once with hreflang alternates.
    urls: list[tuple[str, str]] = [("/learn/", "weekly")]
    for c in courses:
        urls.append((f"/learn/{c['folder']}/", "weekly"))
        if guide_sources[c["folder"]]:
            urls.append((f"/learn/{c['folder']}/guide/", "weekly"))

    for lang in LANGS:
        U = _ui(lang)
        out_root = _out_dir(lang)

        # Per-course landing pages (flat cards — hub gets the wow treatment).
        for c in courses:
            folder = c["folder"]
            en_title = c.get("title") or folder
            en_tagline = c.get("tagline") or c.get("description") or ""
            en_desc = c.get("description") or en_tagline
            title = _tr("courses", folder, lang, "title", en_title)
            tagline = _tr("courses", folder, lang, "tagline", en_tagline)
            desc = _tr("courses", folder, lang, "description", en_desc)

            course_url = f"{ext.get('courses_portal', '').rstrip('/')}/{folder}/"
            course_path = f"/learn/{folder}/"
            sources = guide_sources[folder]
            primary_url = "guide/" if sources else course_url
            primary_label = U("course_read_guide" if sources else "course_open_full")
            labs_link = (
                f'<a class="btn" href="{html.escape(course_url)}">{html.escape(U("course_labs_colab"))}</a>'
                if sources else ""
            )
            body = (
                f'<div class="wrap article"><p class="eyebrow">{html.escape(U("course_academy"))}</p>'
                f"<h1>{html.escape(title)}</h1>"
                f'<p class="lede">{html.escape(desc)}</p>'
                f'<div class="hero-cta">'
                f'<a class="btn primary" href="{html.escape(primary_url)}">{html.escape(primary_label)}</a>'
                f"{labs_link}"
                f'<a class="btn" href="https://github.com/alexar76/aimarket-courses/tree/main/{html.escape(folder)}">{html.escape(U("course_source_github"))}</a>'
                f"</div>"
                f'<section class="section"><h2>{html.escape(U("course_what_you_build"))}</h2><p>{html.escape(tagline)}</p>'
                f"<p>{html.escape(U('course_labs_para'))}</p></section>"
                f'<section class="section related"><h2>{html.escape(U("course_also_explore"))}</h2><ul>'
                f'<li><a href="{html.escape(_link(base, lang, "/guides/"))}">{html.escape(U("course_dev_guides"))}</a></li>'
                f'<li><a href="{html.escape(_link(base, lang, "/oracles/"))}">{html.escape(U("course_verifiable_oracles"))}</a></li>'
                f"</ul></section></div>"
            )
            ld = {
                "@context": "https://schema.org",
                "@type": "Course",
                "name": title,
                "description": desc,
                "provider": {"@type": "Organization", "name": "AIMarket", "url": _copy_canonical_origin(cfg)},
                "url": _canonical_link(cfg, lang, f"/learn/{folder}/"),
                "isAccessibleForFree": True,
                "inLanguage": LANGS,
            }
            html_out = _page_shell(
                base=base,
                path=course_path,
                lang=lang,
                title=f"{title} — AIMarket Course",
                description=desc[:300],
                body=body,
                nav_current="/learn",
                keywords=[title.lower(), "python course", "AI agents", "AIMarket"],
                og_type="article",
                json_ld=ld,
                cfg=cfg,
            )
            _write(out_root / "learn" / folder / "index.html", html_out)
            if sources:
                _write_course_guide(base, cfg, lang, course_path, title, desc, sources)

        # Hub — galaxy canvas + track filters + animated cards.
        track_blocks: list[str] = []
        for track_id, label_key, icon, folders in LEARN_TRACKS:
            cards: list[str] = []
            for folder in folders:
                c = by_folder.get(folder)
                if not c:
                    continue
                en_title = c.get("title") or folder
                en_tagline = c.get("tagline") or c.get("description") or ""
                title = _tr("courses", folder, lang, "title", en_title)
                tagline = _tr("courses", folder, lang, "tagline", en_tagline)
                labs = len(c.get("labs") or [])
                modules = len(c.get("modules") or {})
                ic = COURSE_ICONS.get(folder, "✦")
                guide_link = (
                    f'<p><a href="{html.escape(folder)}/guide/">{html.escape(U("course_read_guide"))}</a></p>'
                    if guide_sources[folder] else ""
                )
                cards.append(
                    f'<article class="learn-card">'
                    f'<div class="ic" aria-hidden="true">{ic}</div>'
                    f'<h3><a href="{html.escape(folder)}/">{html.escape(title)}</a></h3>'
                    f"<p>{html.escape(tagline)}</p>"
                    f"{guide_link}"
                    f'<div class="chips"><span class="chip hot">{modules} {html.escape(U("chip_modules"))}</span>'
                    f'<span class="chip">{labs} {html.escape(U("chip_labs"))}</span>'
                    f'<span class="chip">{html.escape(U("langs_chip"))}</span></div></article>'
                )
            if not cards:
                continue
            track_blocks.append(
                f'<section class="learn-track" data-track="{html.escape(track_id)}">'
                f'<div class="learn-track-head"><h2>{html.escape(icon + " " + U(label_key))}</h2></div>'
                f'<div class="learn-grid">{"".join(cards)}</div></section>'
            )

        eyebrow = _fmt(U("course_hub_eyebrow"), n=n)
        tracks_label = _fmt(U("course_hub_tracks"), n=n)
        meta_desc = _fmt(U("course_hub_meta_desc"), n=n)
        browse_url = "#course-tracks" if has_guides else ext.get("courses_portal", "")
        browse_label = U("course_browse_guides" if has_guides else "course_hub_full_portal")
        hub_body = (
            '<header class="learn-hero-stage">'
            '<canvas id="learn-galaxy" aria-hidden="true"></canvas>'
            '<div class="learn-nebula" aria-hidden="true"></div>'
            f'<div class="wrap hero"><p class="eyebrow"><span class="pip" aria-hidden="true"></span>'
            f"{html.escape(eyebrow)}</p>"
            f'<h1>{html.escape(U("course_hub_h1"))}</h1>'
            f'<p class="lede">{html.escape(U("course_hub_lede"))}</p>'
            f'<div class="hero-cta"><a class="btn primary" href="{html.escape(browse_url)}">'
            f'{html.escape(browse_label)}</a>'
            f'<a class="btn" href="{html.escape(_link(base, lang, "/school/"))}">'
            f'{html.escape(U("course_hub_school_clips"))}</a></div>'
            f'<div class="learn-meta"><span><b>{n}</b> {html.escape(U("course_hub_stat_academies"))}</span>'
            f'<span><b>4</b> {html.escape(U("course_hub_stat_tracks"))}</span>'
            f'<span><b>5</b> {html.escape(U("course_hub_stat_langs"))}</span></div></div>'
            "</header>"
            f'<div id="course-tracks" class="wrap section"><h2>{html.escape(tracks_label)}</h2>'
            f'<div class="learn-filter" role="group" aria-label="Filter by track">'
            f'<button type="button" class="active" data-filter="all">{html.escape(U("course_hub_filter_all"))}</button>'
            f'<button type="button" data-filter="builder">{html.escape(U("course_hub_filter_builder"))}</button>'
            f'<button type="button" data-filter="security">{html.escape(U("course_hub_filter_security"))}</button>'
            f'<button type="button" data-filter="physical">{html.escape(U("course_hub_filter_physical"))}</button>'
            f'<button type="button" data-filter="proofs">{html.escape(U("course_hub_filter_proofs"))}</button>'
            f"</div>{''.join(track_blocks)}</div>"
        )
        fonts = '<link rel="stylesheet" href="/fonts/fonts.css" />\n'
        script = f'<script src="{html.escape(base)}/shared/learn.js?v=3" defer></script>\n'
        hub = _page_shell(
            base=base,
            path="/learn/",
            lang=lang,
            title="AIMarket Courses — Learn Agent Orchestration, Oracles & MCP Security",
            description=meta_desc,
            body=hub_body,
            nav_current="/learn",
            keywords=[
                "AI agent course",
                "MCP security tutorial",
                "verifiable randomness course",
                "GAIA ATLAS sensors",
                "federation peer hubs",
                "post-quantum hybrid signing",
            ],
            json_ld={
                "@context": "https://schema.org",
                "@type": "CollectionPage",
                "name": "AIMarket Courses",
                "url": _canonical_link(cfg, lang, "/learn/"),
                "inLanguage": LANGS,
                "numberOfItems": n,
            },
            cfg=cfg,
            body_class="learn-hub",
            extra_head=fonts,
            extra_foot=script,
            hide_bg_glow=True,
        )
        _write(out_root / "learn" / "index.html", hub)
    return urls


def _build_oracles(base: str, cfg: dict[str, Any]) -> list[tuple[str, str]]:
    oracles = _parse_oracles_ts()
    if not oracles:
        return []
    ext = cfg.get("external", {})
    live = ext.get("oracles_live", "https://oracles.modelmarket.dev").rstrip("/")
    # Canonical (en) sitemap paths, emitted once with hreflang alternates.
    urls: list[tuple[str, str]] = [("/oracles/", "weekly")]
    for o in oracles:
        urls.append((f"/oracles/{o['slug']}/", "weekly"))

    for lang in LANGS:
        U = _ui(lang)
        out_root = _out_dir(lang)
        cards = []
        for o in oracles:
            slug = o["slug"]
            skill = _tr("oracles", slug, lang, "skill", o["skill"])
            blurb = _tr("oracles", slug, lang, "blurb", o["blurb"])
            # `math` is math-with-symbols → kept in English (glossary rule).
            math = _tr("oracles", slug, lang, "math", o["math"])
            cards.append(
                f'<article class="card oracle"><span class="oracle-accent" style="background:{html.escape(o["accent"])}"></span>'
                f'<h3><a href="{html.escape(slug)}/">{html.escape(o["name"])}</a></h3>'
                f'<p class="skill">{html.escape(skill)}</p>'
                f'<p class="blurb">{html.escape(blurb)}</p></article>'
            )

            cap_rows = "".join(
                f"<tr><td>{html.escape(c['id'])}</td><td>{html.escape(c['price'])}</td>"
                f"<td>{html.escape(c['what'])}</td></tr>"
                for c in o["caps"]
            )
            live_link = f"{live}/?o={slug}"
            umbral = ""
            if o.get("cockpit_url"):
                umbral = f'<a class="btn" href="{html.escape(live + o["cockpit_url"])}">{html.escape(U("oracle_umbral"))}</a>'
            desc = f"{o['name']}: {skill}. {blurb}"
            body = (
                '<div class="wrap article">'
                f'<p class="eyebrow" style="color:{html.escape(o["accent"])}">{html.escape(U("oracle_eyebrow"))}</p>'
                f"<h1>{html.escape(o['name'])}</h1>"
                f'<p class="meta">{html.escape(skill)} · {o["tests"]} {html.escape(U("oracle_tests"))} · {html.escape(U("oracle_ppc"))}</p>'
                f'<p class="lede">{html.escape(blurb)}</p>'
                f'<div class="hero-cta">'
                f'<a class="btn primary" href="{html.escape(live_link)}">{html.escape(U("oracle_live_demo"))}</a>'
                f"{umbral}"
                f'<a class="btn" href="{html.escape(_link(base, lang, "/guides/call-verifiable-oracle/"))}">{html.escape(U("oracle_how_to_call"))}</a>'
                f"</div>"
                f'<section class="section prose"><h2>{html.escape(U("oracle_mathematics"))}</h2><p>{html.escape(math)}</p></section>'
                f'<section class="section"><h2>{html.escape(U("oracle_capabilities"))}</h2>'
                f'<table class="cap-table"><thead><tr><th>{html.escape(U("th_id"))}</th>'
                f'<th>{html.escape(U("th_price"))}</th><th>{html.escape(U("th_output"))}</th></tr></thead>'
                f"<tbody>{cap_rows}</tbody></table></section>"
                f'<section class="section related"><h2>{html.escape(U("oracle_related"))}</h2><ul>'
                f'<li><a href="{html.escape(_link(base, lang, "/learn/verifiable-randomness-course/"))}">'
                f'{html.escape(_tr("courses", "verifiable-randomness-course", lang, "title", "Verifiable Randomness & Cryptographic Time"))}</a></li>'
                f'<li><a href="{html.escape(ext.get("oracle_gateway_glama", ""))}">MCP oracle gateway (Glama)</a></li>'
                f"</ul></section></div>"
            )
            ld = {
                "@context": "https://schema.org",
                "@type": "SoftwareApplication",
                "name": f"{o['name']} Oracle",
                "applicationCategory": "DeveloperApplication",
                "description": blurb,
                "url": _canonical_link(cfg, lang, f"/oracles/{slug}/"),
                "inLanguage": lang,
                "offers": {"@type": "Offer", "price": "0.001", "priceCurrency": "USD"},
            }
            html_out = _page_shell(
                base=base,
                path=f"/oracles/{slug}/",
                lang=lang,
                title=f"{o['name']} — Verifiable Oracle for AI Agents",
                description=desc[:300],
                body=body,
                nav_current="/oracles",
                keywords=_oracle_keywords(o),
                og_type="article",
                json_ld=ld,
                cfg=cfg,
            )
            _write(out_root / "oracles" / slug / "index.html", html_out)

        gaia = ext.get("gaia_live", "https://iot.modelmarket.dev").rstrip("/")
        hub = _page_shell(
            base=base,
            path="/oracles/",
            lang=lang,
            title="17 Verifiable Math Oracles for Autonomous AI Agents",
            description="Pay-per-call oracles with independently verifiable outputs — "
            "VRF, VDF, reputation, optimization, topology, and more. Plus GAIA physical "
            "IoT relays on the same Hub. AIMarket Protocol v2.",
            body=(
                f'<div class="wrap hero"><p class="eyebrow">{html.escape(U("oracle_hub_eyebrow"))}</p>'
                f'<h1>{html.escape(U("oracle_hub_h1"))}</h1>'
                f'<p class="lede">{html.escape(U("oracle_hub_lede"))}</p>'
                f'<div class="hero-cta"><a class="btn primary" href="{html.escape(live)}">{html.escape(U("oracle_hub_live_portal"))}</a>'
                f'<a class="btn" href="{html.escape(_link(base, lang, "/guides/call-verifiable-oracle/"))}">{html.escape(U("oracle_hub_quickstart"))}</a></div></div>'
                f'<div class="wrap section"><h2>{html.escape(U("oracle_hub_gaia_title"))}</h2>'
                f'<p class="lede">{html.escape(U("oracle_hub_gaia_lede"))}</p>'
                f'<div class="hero-cta"><a class="btn" href="{html.escape(gaia)}">{html.escape(U("oracle_hub_gaia_cta"))}</a>'
                f'<a class="btn" href="{html.escape(ext.get("hub", "https://modelmarket.dev").rstrip("/"))}">Hub search ↗</a></div></div>'
                f'<div class="wrap section"><h2>{html.escape(U("oracle_hub_all"))}</h2>'
                f'<div class="grid">{"".join(cards)}</div></div>'
            ),
            nav_current="/oracles",
            keywords=["verifiable oracle", "VRF", "VDF", "agent randomness", "LUMEN reputation", "GAIA IoT"],
            cfg=cfg,
        )
        _write(out_root / "oracles" / "index.html", hub)
    return urls


def _excerpt(md: str, limit: int) -> str:
    """The first `limit` characters of a guide, ended at a line boundary.

    A plain slice cut a table row in half — the HELIOS row of agent-economy-overview went live
    as "[github.com/alexar76/helios](https://git". Ending at the last line break keeps every
    row, link and list item whole; a code fence the cut would leave open is dropped with it.
    """
    if len(md) <= limit:
        return md
    head = md[:limit]
    cut = head.rfind("\n")
    if cut > 0:
        head = head[:cut]
    lines = head.split("\n")
    fences = [i for i, line in enumerate(lines) if line.strip().startswith("```")]
    if len(fences) % 2:
        lines = lines[: fences[-1]]
    return "\n".join(lines).rstrip() + "\n"


def _build_guides(base: str, cfg: dict[str, Any]) -> list[tuple[str, str]]:
    guides_path = SEO_ROOT / "data" / "guides.yaml"
    if not guides_path.is_file():
        return []
    guides_cfg = _load_yaml(guides_path).get("guides") or []
    if not guides_cfg:
        return []

    # Pre-render each guide's English prose body once (guide BODY stays English;
    # only title/description/chrome are localized).
    prepared: list[dict[str, Any]] = []
    for g in guides_cfg:
        source = ROOT / g["source"]
        if not source.is_file():
            continue
        md = source.read_text(encoding="utf-8")
        if g.get("excerpt_chars"):
            md = _excerpt(md, int(g["excerpt_chars"]))
        md_body = re.sub(r"^#\s+.+\n+", "", md, count=1)  # drop dup H1
        prepared.append({"g": g, "prose": _md_to_html(md_body, src_rel=g["source"])})

    if not prepared:
        return []

    # Canonical (en) sitemap paths, emitted once with hreflang alternates.
    urls: list[tuple[str, str]] = [("/guides/", "weekly")]
    for item in prepared:
        urls.append((f"/guides/{item['g']['slug']}/", "monthly"))

    for lang in LANGS:
        U = _ui(lang)
        out_root = _out_dir(lang)
        cards = []
        for item in prepared:
            g = item["g"]
            prose = item["prose"]
            slug = g["slug"]
            title = _tr("guides", slug, lang, "title", g["title"])
            desc = _tr("guides", slug, lang, "description", g["description"])

            related_oracles = g.get("related_oracles") or []
            related_courses = g.get("related_courses") or []
            rel = ""
            if related_oracles or related_courses:
                lis = []
                for o in related_oracles:
                    lis.append(
                        f'<li><a href="{html.escape(_link(base, lang, f"/oracles/{o}/"))}">{html.escape(o.title())}</a></li>'
                    )
                for c in related_courses:
                    label = _tr("courses", c, lang, "title", c.replace("-", " "))
                    lis.append(
                        f'<li><a href="{html.escape(_link(base, lang, f"/learn/{c}/"))}">{html.escape(label)}</a></li>'
                    )
                rel = (
                    f'<section class="section related"><h2>{html.escape(U("guide_related"))}</h2>'
                    f'<ul>{"".join(lis)}</ul></section>'
                )

            cards.append(
                f'<article class="card"><h3><a href="{html.escape(slug)}/">{html.escape(title)}</a></h3>'
                f"<p>{html.escape(desc[:160])}…</p></article>"
            )

            body = (
                f'<div class="wrap article"><p class="eyebrow">{html.escape(U("guide_eyebrow"))}</p>'
                f"<h1>{html.escape(title)}</h1>"
                f'<p class="meta">{html.escape(desc)}</p>'
                f'<div class="prose">{prose}</div>{rel}</div>'
            )
            ld = {
                "@context": "https://schema.org",
                "@type": "TechArticle",
                "headline": title,
                "description": desc,
                "url": _canonical_link(cfg, lang, f"/guides/{slug}/"),
                "inLanguage": lang,
                "author": {"@type": "Organization", "name": "AICOM"},
            }
            html_out = _page_shell(
                base=base,
                path=f"/guides/{slug}/",
                lang=lang,
                title=f"{title} — AICOM Guide",
                description=desc,
                body=body,
                nav_current="/guides",
                keywords=g.get("keywords") or [],
                og_type="article",
                json_ld=ld,
                cfg=cfg,
            )
            _write(out_root / "guides" / slug / "index.html", html_out)

        hub = _page_shell(
            base=base,
            path="/guides/",
            lang=lang,
            title="AICOM Developer Guides — Oracles, MCP Security & Agent Economy",
            description="Step-by-step guides for calling verifiable oracles, securing MCP agents, "
            "and joining the AIMarket economy as a consumer or supplier.",
            body=(
                f'<div class="wrap hero"><p class="eyebrow">{html.escape(U("guide_hub_eyebrow"))}</p>'
                f'<h1>{html.escape(U("guide_hub_h1"))}</h1>'
                f'<p class="lede">{html.escape(U("guide_hub_lede"))}</p></div>'
                f'<div class="wrap section"><div class="grid">{"".join(cards)}</div></div>'
            ),
            nav_current="/guides",
            keywords=["MCP guide", "verifiable oracle tutorial", "agent economy"],
            cfg=cfg,
        )
        _write(out_root / "guides" / "index.html", hub)
    return urls


def _inject_encyclopedia_head(html_text: str, *, base: str, rel_path: str, title: str, desc: str, cfg: dict[str, Any]) -> str:
    extra = _meta_head(
        base=base,
        path=rel_path,
        title=title,
        description=desc,
        keywords=["AICOM encyclopedia", "agent economy", "autonomous agents"],
        cfg=cfg,
        include_seo_css=False,
        hreflang=False,  # encyclopedia has its own per-language mirror
    )
    if "<head>" in html_text:
        # Replace existing minimal head tags without duplicating charset/title from source
        html_text = re.sub(r"<meta charset[^>]*>\s*", "", html_text)
        html_text = re.sub(r"<meta name=\"viewport\"[^>]*>\s*", "", html_text)
        html_text = re.sub(r"<title>[^<]*</title>\s*", "", html_text)
        return html_text.replace("<head>", f"<head>\n{extra}", 1)
    return html_text


def _build_encyclopedia(base: str, cfg: dict[str, Any]) -> list[tuple[str, str]]:
    dest = OUT_ROOT / "encyclopedia"
    if not ENCYCLOPEDIA_SRC.is_dir():
        return []
    if dest.exists():
        shutil.rmtree(dest)

    ignore = shutil.ignore_patterns("scripts", "*.mjs", "content")
    shutil.copytree(ENCYCLOPEDIA_SRC, dest, ignore=ignore)

    urls: list[tuple[str, str]] = [("/encyclopedia/", "monthly")]
    desc = "Premium storybook guide to the AICOM federated autonomous-agent economy — ideology, oracles, ARGUS, deploy."
    titles = {
        "index.html": "AICOM Cosmic Encyclopedia — Choose Your Language",
        "en/index.html": "AICOM Cosmic Encyclopedia — English",
        "ru/index.html": "AICOM Cosmic Encyclopedia — Русский",
        "es/index.html": "AICOM Cosmic Encyclopedia — Español",
        "fr/index.html": "AICOM Cosmic Encyclopedia — Français",
        "zh/index.html": "AICOM Cosmic Encyclopedia — 中文",
    }
    lang_dirs = ("en", "ru", "es", "fr", "zh")
    missing = [rel for rel in titles if rel != "index.html" and not (dest / rel).is_file()]
    if missing:
        raise SystemExit(
            "encyclopedia locales missing after copy from docs/encyclopedia/: "
            + ", ".join(missing)
            + " — run: node docs/encyclopedia/scripts/generate-encyclopedia.mjs all"
        )
    for rel, title in titles.items():
        fp = dest / rel
        if not fp.is_file():
            continue
        rel_url = "/encyclopedia/" + ("" if rel == "index.html" else rel.replace("index.html", ""))
        text = fp.read_text(encoding="utf-8")
        text = _inject_encyclopedia_head(text, base=base, rel_path=rel_url, title=title, desc=desc, cfg=cfg)
        # Fix relative css paths when served from subpaths
        if rel != "index.html":
            text = text.replace('href="shared/', 'href="../shared/')
            text = text.replace('href="pdf/', 'href="../pdf/')
            for d in lang_dirs:
                text = text.replace(f'href="{d}/', f'href="../{d}/')
        fp.write_text(text, encoding="utf-8")
        urls.append((rel_url, "monthly"))

    return urls


XHTML_NS = "http://www.w3.org/1999/xhtml"


def _build_sitemap(
    base: str,
    alt_urls: list[tuple[str, str]],
    plain_urls: list[tuple[str, str]] | None = None,
    cfg: dict[str, Any] | None = None,
) -> None:
    """Emit sitemap.xml.

    `alt_urls` are canonical (en) paths that get one <url> each with the en loc
    plus <xhtml:link rel="alternate"> entries for every language + x-default.
    `plain_urls` (home, encyclopedia language mirror) are emitted as bare <url>.
    """
    ET.register_namespace("xhtml", XHTML_NS)
    urlset = ET.Element(
        "urlset",
        {"xmlns": "http://www.sitemaps.org/schemas/sitemap/0.9"},
    )
    today = date.today().isoformat()
    seen: set[str] = set()
    copy_origin = _copy_canonical_origin(cfg or {})
    root_origin = _root_canonical_origin(base)

    def _add(path: str, freq: str, alternates: bool) -> None:
        if path in seen:
            return
        seen.add(path)
        # "/" is the atlas root. Every other path in this sitemap is a modeldev copy.
        origin = root_origin if path == "/" else copy_origin
        u = ET.SubElement(urlset, "url")
        ET.SubElement(u, "loc").text = f"{origin}{path}"
        ET.SubElement(u, "lastmod").text = today
        ET.SubElement(u, "changefreq").text = freq
        pri = "1.0" if path == "/" else "0.8" if path.count("/") <= 2 else "0.6"
        ET.SubElement(u, "priority").text = pri
        if alternates:
            for l in LANGS:
                ET.SubElement(
                    u,
                    f"{{{XHTML_NS}}}link",
                    {"rel": "alternate", "hreflang": l, "href": f"{origin}{_lang_prefix(l)}{path}"},
                )
            ET.SubElement(
                u,
                f"{{{XHTML_NS}}}link",
                {"rel": "alternate", "hreflang": "x-default", "href": f"{origin}{path}"},
            )

    _add("/", "daily", alternates=False)
    for path, freq in plain_urls or []:
        _add(path, freq, alternates=False)
    for path, freq in alt_urls:
        _add(path, freq, alternates=True)

    rough = ET.tostring(urlset, encoding="unicode")
    pretty = minidom.parseString(rough).toprettyxml(indent="  ")
    lines = [ln for ln in pretty.splitlines() if ln.strip()]
    _write(OUT_ROOT / "sitemap.xml", "\n".join(lines) + "\n")


def _build_robots(base: str) -> None:
    content = textwrap.dedent(
        f"""\
        User-agent: *
        Allow: /

        Sitemap: {base}/sitemap.xml
        """
    )
    _write(OUT_ROOT / "robots.txt", content)


def _copy_shared_assets() -> None:
    dest = OUT_ROOT / "shared"
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SEO_ROOT / "shared" / "seo.css", dest / "seo.css")
    learn_js = SEO_ROOT / "shared" / "learn.js"
    if learn_js.is_file():
        shutil.copy2(learn_js, dest / "learn.js")


def build(*, base_url: str | None = None) -> dict[str, Any]:
    cfg = _load_config()
    base = _base_url(cfg, base_url)
    _copy_shared_assets()
    # Localized sections: each canonical (en) path is emitted in all LANGS.
    alt_urls: list[tuple[str, str]] = []
    alt_urls.extend(_build_learn(base, cfg))
    alt_urls.extend(_build_oracles(base, cfg))
    alt_urls.extend(_build_guides(base, cfg))
    # Encyclopedia keeps its own per-language mirror (not the "/{lang}" scheme).
    enc_urls = _build_encyclopedia(base, cfg)
    _build_sitemap(base, alt_urls, enc_urls, cfg)
    _build_robots(base)
    # Localized HTML pages actually written = canonical paths × languages,
    # plus the encyclopedia mirror pages and the home entry.
    generated = len(alt_urls) * len(LANGS) + len(enc_urls) + 1
    return {
        "base_url": base,
        "canonical_urls": len(alt_urls) + len(enc_urls) + 1,
        "pages": generated,
        "languages": len(LANGS),
        "out": str(OUT_ROOT),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build SEO landings into ecosystem-landing/")
    parser.add_argument(
        "--base-url",
        help="Canonical site origin (default: seo.config.yaml or SEO_BASE_URL env)",
    )
    args = parser.parse_args()
    result = build(base_url=args.base_url)
    print(
        f"OK: {result['pages']} pages across {result['languages']} languages "
        f"({result['canonical_urls']} canonical URLs) → {result['out']} "
        f"(base={result['base_url']})"
    )


if __name__ == "__main__":
    main()
