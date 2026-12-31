"""Hidden files and folders are never a page: an SPA fallback must not answer them with 200.

On 2026-12-25 magic-ai-factory.com and the oracles, use and warden sites returned their home page
with a 200 for /.env.local, /.pypirc and /.git/HEAD. Nothing leaked, but scanners record such an
answer as an exposed secret file. The rule lives in one snippet that every single-page host gets
through seo-crawl-defaults.conf.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NGINX = ROOT / "deploy" / "nginx"
SNIPPET = NGINX / "snippets" / "hidden-paths.conf"
INCLUDE = "include /etc/nginx/snippets/hidden-paths.conf;"


def _rule() -> re.Pattern[str]:
    text = "\n".join(line for line in SNIPPET.read_text().splitlines() if not line.lstrip().startswith("#"))
    found = re.findall(r"location\s+~\s+(\S+)\s*\{\s*return 404;\s*\}", text)
    assert len(found) == 1, "one case-sensitive regex location that returns 404"
    return re.compile(found[0])  # the PCRE in the snippet uses nothing Python's re reads differently


@pytest.mark.parametrize("path", [
    "/.env", "/.env.local", "/.env.production.local", "/.git/HEAD", "/.git/config", "/.pypirc", "/.aws/credentials",
    "/.dev.vars", "/app/.env", "/.well-known/.hidden", "/.well-knownx/a", "/.htaccess", "/.DS_Store",
])
def test_hidden_paths_are_refused(path):
    assert _rule().search(path)


@pytest.mark.parametrize("path", [
    "/", "/index.html", "/assets/app.v1.2.js", "/robots.txt", "/.well-known/acme-challenge/token",
    "/.well-known", "/.well-known/agent-card.json", "/ai-market/v2/.well-known/ai-market.json",
    "/.well-known/erc-8004/feedback/warden-1231623-20261221.json", "/blog/a-post-about-.env-files",
    "/s/3229232f700db32b", "/files/report.final.pdf",
])
def test_pages_assets_and_well_known_are_left_to_the_site(path):
    assert not _rule().search(path)


def test_every_single_page_host_gets_the_rule_once():
    shared = (NGINX / "snippets" / "seo-crawl-defaults.conf").read_text()
    assert shared.count(INCLUDE) == 1
    for conf in sorted(NGINX.glob("*.conf")):
        text = conf.read_text()
        through_shared = "include /etc/nginx/snippets/seo-crawl-defaults.conf;" in text
        direct = text.count(INCLUDE)
        # nginx refuses the same location twice in one server block, so a host has one route to the rule.
        assert not (through_shared and direct), conf.name
        assert direct <= 1, conf.name
    for name in ("magic-ai-factory.com.conf", "magic-ai-factory.com.production.conf"):
        assert (NGINX / name).read_text().count(INCLUDE) == 1, name
    for name in ("oracles.modelmarket.dev.conf", "use.modelmarket.dev.conf", "warden.modelmarket.dev.conf"):
        assert "include /etc/nginx/snippets/seo-crawl-defaults.conf;" in (NGINX / name).read_text(), name


def test_no_host_that_gets_the_rule_serves_a_hidden_path_it_would_shadow():
    """A plain prefix location loses to a regex one. A host that serves /.something by such a location would go 404."""
    for conf in sorted(NGINX.glob("*.conf")):
        text = conf.read_text()
        if INCLUDE not in text and "seo-crawl-defaults.conf" not in text:
            continue
        for kind, path in re.findall(r"location\s+(=|\^~|~\*?|)\s*(/\.[^\s{]*)", text):
            if path.startswith("/.well-known"):
                continue
            assert kind in ("=", "^~"), f"{conf.name}: location {path} would be shadowed by hidden-paths.conf"


def test_pantheon_gets_the_rule_in_its_https_block():
    text = (ROOT / "pantheon" / "deploy" / "nginx" / "pantheon.modelmarket.dev.conf").read_text()
    assert text.count(INCLUDE) == 1 and text.index(INCLUDE) > text.index("listen 443")


@pytest.mark.parametrize("conf", ["metis/deploy/nginx.conf", "cite-desks/deploy/nginx.desks.conf"])
def test_the_container_nginx_carries_the_rule_inline_in_every_site_block(conf):
    # metis-nginx mounts one file and no snippets folder: the rule is written into each HTTPS block that serves pages.
    inline = "location ~ " + _rule().pattern + " { return 404; }"
    blocks = re.split(r"^server\s*\{", (ROOT / conf).read_text(), flags=re.M)[1:]
    serving = [b for b in blocks if re.search(r"^\s*listen[^;]*443", b, re.M) and re.search(r"^\s*location ", b, re.M)]
    assert serving and all(b.count(inline) == 1 for b in serving)


def test_the_metis_nginx_template_does_not_bring_openazimuth_back():
    # Removed from the host on 2026-09-11, back within three days from this template, removed again on 2026-12-25.
    text = (ROOT / "metis/deploy/nginx.conf").read_text()
    assert "openazimuth" not in "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
