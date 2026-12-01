"""
Optional extra markup in ``<head>`` of generated static HTML (verification meta, etc.).

Configured via ``general.published_site_head_html`` in ``config.yaml`` (Admin → Settings).
Injected when Developer completes — same hook as ``site_badge``.
Google Analytics / gtag snippets are stripped and never injected.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Iterator

from core.paths import config_path
from core.config_merge import load_merged_config

logger = logging.getLogger(__name__)

CONFIG_PATH = config_path()
MARKER_BEGIN = "aifactory-published-site-head begin"
MARKER_END = "aifactory-published-site-head end"
MAX_SNIPPET_CHARS = 100_000

_GA_MARKERS = (
    "googletagmanager.com/gtag",
    "google-analytics.com",
    "www.googletagmanager.com",
)


def _contains_ga_marker(text: str) -> bool:
    lower = text.lower()
    return any(m in lower for m in _GA_MARKERS)


def _iter_script_spans(html: str) -> Iterator[tuple[int, int, str, str]]:
    """Linear scan for ``<script…>…</script>`` spans — no HTML-filter regex (CodeQL)."""
    lower = html.lower()
    i = 0
    n = len(html)
    while i < n:
        start = lower.find("<script", i)
        if start < 0:
            return
        if start + 7 < n and html[start + 7] not in " \t\r\n/>":
            # Not a real <script word boundary (e.g. <scripted).
            i = start + 7
            continue
        gt = html.find(">", start)
        if gt < 0:
            return
        attrs = html[start + 7 : gt]
        close = lower.find("</script", gt + 1)
        if close < 0:
            return
        close_end = html.find(">", close)
        if close_end < 0:
            return
        yield start, close_end + 1, attrs, html[gt + 1 : close]
        i = close_end + 1


def _strip_ga_html_comments(html: str) -> str:
    """Drop ``<!-- … -->`` comments that mention Google/gtag — linear, bounded finds."""
    out: list[str] = []
    i = 0
    n = len(html)
    while i < n:
        start = html.find("<!--", i)
        if start < 0:
            out.append(html[i:])
            break
        end = html.find("-->", start + 4)
        if end < 0:
            out.append(html[i:])
            break
        comment = html[start : end + 3]
        cl = comment.lower()
        if "google tag" in cl or "gtag.js" in cl or "independent ai family ga" in cl:
            # Keep surrounding whitespace/newlines tidy when the comment was alone on a line.
            j = start
            while j > i and html[j - 1] in " \t":
                j -= 1
            k = end + 3
            if k < n and html[k] == "\n":
                k += 1
            out.append(html[i:j])
            i = k
            continue
        out.append(html[i : end + 3])
        i = end + 3
    return "".join(out)


def strip_google_analytics_html(html: str) -> str:
    """Remove gtag / GA4 loaders so a stored admin snippet cannot ship Google tags."""
    if not html:
        return html
    out = _strip_ga_html_comments(html)
    # Drop loader + inline init scripts by reconstructing without matching spans.
    pieces: list[str] = []
    cursor = 0
    for start, end, attrs, body in _iter_script_spans(out):
        pieces.append(out[cursor:start])
        attrs_l = attrs.lower()
        body_l = body.lower()
        drop = False
        if "googletagmanager.com/gtag/js" in attrs_l or "google-analytics.com" in attrs_l:
            drop = True
        elif (
            "datalayer" in body_l
            and "function gtag" in body_l
            and "gtag(" in body_l
            and ("'config'" in body_l or '"config"' in body_l)
        ):
            drop = True
        if not drop:
            pieces.append(out[start:end])
        cursor = end
    pieces.append(out[cursor:])
    return "".join(pieces)


def _read_general() -> dict[str, Any]:
    try:
        raw = load_merged_config(CONFIG_PATH)
        if not isinstance(raw, dict):
            return {}
        g = raw.get("general")
        return g if isinstance(g, dict) else {}
    except Exception as e:
        logger.debug("site_head_snippet: could not read config: %s", e)
        return {}


def _wrap_snippet(snippet: str) -> str:
    body = snippet.strip()
    return (
        f"<!-- {MARKER_BEGIN} -->\n"
        f"{body}\n"
        f"<!-- {MARKER_END} -->\n"
    )


def inject_published_site_head_if_configured(data_root: Path, product_id: str) -> None:
    general = _read_general()
    raw = str(general.get("published_site_head_html") or "")
    snippet = strip_google_analytics_html(raw).strip()
    if not snippet or _contains_ga_marker(snippet):
        return
    if len(snippet) > MAX_SNIPPET_CHARS:
        logger.warning("site_head_snippet: snippet exceeds max length, truncating")
        snippet = snippet[:MAX_SNIPPET_CHARS]

    block = _wrap_snippet(snippet)
    code_dir = data_root / "code" / product_id
    if not code_dir.is_dir():
        return

    for html_file in code_dir.rglob("*.html"):
        try:
            content = html_file.read_text(encoding="utf-8")
        except Exception:
            continue
        if MARKER_BEGIN in content:
            continue
        lower = content.lower()
        close_at = lower.find("</head")
        if close_at >= 0:
            new_content = content[:close_at] + block + content[close_at:]
        else:
            open_at = lower.find("<head")
            if open_at < 0:
                logger.debug("site_head_snippet: no <head> in %s, skip", html_file)
                continue
            gt = content.find(">", open_at)
            if gt < 0:
                continue
            new_content = content[: gt + 1] + "\n" + block + content[gt + 1 :]
        try:
            html_file.write_text(new_content, encoding="utf-8")
        except Exception:
            continue
