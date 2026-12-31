#!/usr/bin/env python3
"""docs/legal/{terms,privacy}.md -> static pages for modelmarket.dev, in the site's own style.

    python3 scripts/build_legal_pages.py            write deploy/nginx/static/modelmarket-root/{terms,privacy}.html
    python3 scripts/build_legal_pages.py --check    fail when a page is older than its text

Knows only the Markdown these two files use: headings, paragraphs, lists, one table, links, code and emphasis.
"""
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "deploy/nginx/static/modelmarket-root"
ABOUT = {"terms": "The terms for using modelmarket.dev and HISTOR: free and paid calls, what the answers mean, and how to reach us.",
         "privacy": "What modelmarket.dev and HISTOR keep about a visitor, why, for how long, and what you can ask for."}


def inline(text: str) -> str:
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\[([^\]]+)\]\((https://[^)\s\"]+)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", text)
    return re.sub(r"\b([\w.]+@gmail\.com)\b", r'<a href="mailto:\1">\1</a>', text)


def render(source: str) -> tuple[str, str]:
    title, out = "", []
    for block in re.split(r"\n\s*\n|\n(?=## )|(?<=\n)(?=- )(?<!- )", source.strip()):
        lines = block.strip().split("\n")
        if lines[0].startswith("## "):
            out.append(f"<h2>{inline(lines[0][3:])}</h2>")
            lines = lines[1:]
        elif lines[0].startswith("# "):
            title = lines[0][2:]
            out.append(f"<h1>{inline(title)}</h1>")
            lines = lines[1:]
        if not lines:
            continue
        if lines[0].startswith("|"):
            rows = [[inline(c.strip()) for c in line.strip("|").split("|")] for line in lines if not re.match(r"^\|[-|]+$", line)]
            cells = lambda row, tag: "".join(f"<{tag}>{c}</{tag}>" for c in row)  # noqa: E731
            out.append('<div class="wide"><table><thead><tr>' + cells(rows[0], "th") + "</tr></thead><tbody>"
                       + "".join(f"<tr>{cells(r, 'td')}</tr>" for r in rows[1:]) + "</tbody></table></div>")
            continue
        text, items = [], []
        for line in lines:
            if line.startswith("- "):
                items.append(line[2:])
            elif items:
                items[-1] += " " + line.strip()
            else:
                text.append(line)
        if text:
            out.append(f"<p>{inline(' '.join(text))}</p>")
        if items:
            out.append("<ul>" + "".join(f"<li>{inline(i)}</li>" for i in items) + "</ul>")
    return title, "\n".join(out)


def page(name: str) -> str:
    title, body = render((ROOT / f"docs/legal/{name}.md").read_text())
    other = {"terms": ("/privacy", "Privacy policy"), "privacy": ("/terms", "Terms of use")}[name]
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(title)} — modelmarket.dev</title><meta name="description" content="{html.escape(ABOUT[name])}">
<link rel="canonical" href="https://modelmarket.dev/{name}"><link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link href="/assets/fonts/fonts.css" rel="stylesheet"><link rel="stylesheet" href="/assets/site.css">
<style>
.legal {{ max-width: 800px; margin: 0 auto; padding: 36px 0 60px; }}
.legal h1 {{ margin-bottom: 8px; }}
.legal h2 {{ margin: 32px 0 8px; font-size: 21px; }}
.legal p, .legal li {{ font-size: 16px; line-height: 1.65; color: var(--muted); margin-bottom: 10px; }}
.legal ul {{ margin: 6px 0 0 20px; }}
.legal a {{ color: var(--cyan); }}
.legal .wide {{ margin: 10px 0 16px; }}
.legal table {{ border-collapse: collapse; width: 100%; font-family: inherit; }}
.legal th, .legal td {{ text-align: left; vertical-align: top; padding: 9px 14px 9px 0; border-bottom: 1px solid var(--brd); font-family: inherit; font-size: 15px; line-height: 1.5; color: var(--muted); }}
.legal th {{ color: var(--ink); }}
@media (max-width: 600px) {{
  .legal thead {{ display: none; }}
  .legal tr, .legal td {{ display: block; }}
  .legal tr {{ padding: 10px 0; border-bottom: 1px solid var(--brd); }}
  .legal td {{ border: 0; padding: 2px 0; }}
  .legal td:first-child {{ color: var(--ink); }}
  .legal td:nth-child(2)::before {{ content: "Why: "; }}
  .legal td:nth-child(3)::before {{ content: "How long: "; }}
}}
</style></head><body><div class="nebula"></div><div class="scan"></div><div class="vignette"></div>
<nav><div class="nav-inner"><a class="brand" href="/"><span class="core"></span> modelmarket.dev</a><div class="nav-links"><a href="/start">Start</a><a href="/pricing">Prices</a><a href="{other[0]}">{other[1]}</a></div></div></nav>
<main class="shell"><div class="legal">
{body}
</div></main></body></html>
"""


def main() -> int:
    stale = []
    for name in ABOUT:
        target, text = OUT / f"{name}.html", page(name)
        if "[NAME]" in text or "[COUNTRY]" in text or "DRAFT" in text:
            sys.exit(f"{name}: a placeholder is left in the text")
        if "--check" in sys.argv[1:]:
            if not target.exists() or target.read_text() != text:
                stale.append(name)
        else:
            target.write_text(text)
    if stale:
        print("run scripts/build_legal_pages.py: " + ", ".join(stale))
    return bool(stale)


if __name__ == "__main__":
    raise SystemExit(main())
