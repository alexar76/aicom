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
from urllib.parse import urlparse

from core.paths import config_path
from core.config_merge import load_merged_config

logger = logging.getLogger(__name__)

CONFIG_PATH = config_path()
MARKER_BEGIN = "aifactory-published-site-head begin"
MARKER_END = "aifactory-published-site-head end"
MAX_SNIPPET_CHARS = 100_000

# Block GA/gtag loader hosts via parsed hostname (CodeQL py/incomplete-url-substring-sanitization).
_GA_APEX_HOSTS = ("googletagmanager.com", "google-analytics.com")
_GA_URL_SCHEMES = frozenset({"http", "https", ""})


def _hostname_is_ga(host: str | None) -> bool:
    if not host:
        return False
    h = host.lower().rstrip(".")
    for apex in _GA_APEX_HOSTS:
        if h == apex or h.endswith("." + apex):
            return True
    return False


def _url_is_ga(url: str) -> bool:
    """True when *url* targets a Google Analytics / Tag Manager host (parsed, not substring)."""
    raw = (url or "").strip().strip("'\"")
    if not raw:
        return False
    if raw.startswith("//"):
        raw = "https:" + raw
    parsed = urlparse(raw)
    scheme = (parsed.scheme or "").lower()
    if scheme not in _GA_URL_SCHEMES:
        return False
    host = parsed.hostname
    if host is None and "://" not in raw:
        host = urlparse("https://" + raw).hostname
    return _hostname_is_ga(host)


def _iter_attr_urls(attrs: str) -> Iterator[str]:
    """Yield ``src=`` / ``href=`` values from a tag attribute string (no regex)."""
    lower = attrs.lower()
    for key in ("src", "href"):
        start = 0
        key_len = len(key)
        while True:
            idx = lower.find(key, start)
            if idx < 0:
                break
            if idx > 0 and (attrs[idx - 1].isalnum() or attrs[idx - 1] in "_-:"):
                start = idx + key_len
                continue
            j = idx + key_len
            while j < len(attrs) and attrs[j] in " \t\r\n":
                j += 1
            if j >= len(attrs) or attrs[j] != "=":
                start = idx + key_len
                continue
            j += 1
            while j < len(attrs) and attrs[j] in " \t\r\n":
                j += 1
            if j >= len(attrs):
                return
            if attrs[j] in "'\"":
                quote = attrs[j]
                j += 1
                end = attrs.find(quote, j)
                if end < 0:
                    return
                yield attrs[j:end]
                start = end + 1
            else:
                end = j
                while end < len(attrs) and attrs[end] not in " \t\r\n>":
                    end += 1
                yield attrs[j:end]
                start = end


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


def _contains_ga_marker(text: str) -> bool:
    """Refuse inject when a GA host URL or gtag init remains after stripping."""
    for _, _, attrs, body in _iter_script_spans(text):
        if any(_url_is_ga(u) for u in _iter_attr_urls(attrs)):
            return True
        body_l = body.lower()
        if (
            "datalayer" in body_l
            and "function gtag" in body_l
            and "gtag(" in body_l
        ):
            return True
    # Non-script tags (link/img/iframe) — scan attribute URLs without substring host checks.
    lower = text.lower()
    pos = 0
    while True:
        lt = lower.find("<", pos)
        if lt < 0:
            break
        gt = text.find(">", lt + 1)
        if gt < 0:
            break
        if text[lt + 1 : lt + 2] != "/":
            attrs_start = lt + 1
            while attrs_start < gt and text[attrs_start] not in " \t\r\n/>":
                attrs_start += 1
            if any(_url_is_ga(u) for u in _iter_attr_urls(text[attrs_start:gt])):
                return True
        pos = gt + 1
    return False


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
        body_l = body.lower()
        drop = False
        if any(_url_is_ga(u) for u in _iter_attr_urls(attrs)):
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
