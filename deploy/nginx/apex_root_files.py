#!/usr/bin/env python3
"""Add the apex host's root files to a modelmarket.dev nginx site file: one host name, a root sitemap, the icon,
the ownership proof a directory asked for, the address for security reports, terms and privacy.

    python3 apex_root_files.py <site file>      edits the file in place; prints what it added, or that it is there

Used for deploy/nginx/modelmarket.dev.conf and, on the host, for the certbot-managed copy of it, which differs from
the template in its TLS lines. It changes nothing else, and running it twice changes nothing the second time.
"""
import sys
from pathlib import Path

NAME = "    server_name modelmarket.dev www.modelmarket.dev;\n"
ROBOTS = "    # The apex robots file advertises the tools, blog and service sitemaps.\n"
ONE_NAME = """    # One name for the site. Whoever reads www is sent to the apex, so a page has one address for search engines.
    # A request that carries a body (an MCP or API call) is answered as before: a client set up with www keeps working.
    set $to_apex "";
    # The name is only compared with one fixed value; the redirect below never repeats what the client sent.
    if ($host = www.modelmarket.dev) { set $to_apex "www"; }  # nosemgrep: generic.nginx.security.request-host-used.request-host-used
    if ($request_method ~ ^(GET|HEAD)$) { set $to_apex "${to_apex}+read"; }
    if ($to_apex = "www+read") { return 301 https://modelmarket.dev$request_uri; }
"""
ROOT_FILES = """    # Crawlers and directories that look only at the root: an index of the three sitemaps, and the site's icon
    # (deploy/nginx/static/modelmarket-root/, installed as /var/www/modelmarket-root/).
    location = /sitemap.xml {
        default_type application/xml;
        return 200 "<?xml version=\\"1.0\\" encoding=\\"UTF-8\\"?>\\n<sitemapindex xmlns=\\"http://www.sitemaps.org/schemas/sitemap/0.9\\">\\n<sitemap><loc>https://modelmarket.dev/tools/sitemap.xml</loc></sitemap>\\n<sitemap><loc>https://modelmarket.dev/blog/sitemap.xml</loc></sitemap>\\n<sitemap><loc>https://modelmarket.dev/services/sitemap.xml</loc></sitemap>\\n</sitemapindex>\\n";
    }
    location = /favicon.ico {
        alias /var/www/modelmarket-root/favicon.ico;
        expires 7d;
    }
    location = /favicon.svg {
        alias /var/www/modelmarket-root/favicon.svg;
        default_type image/svg+xml;
        expires 7d;
    }

"""

OWNER_PROOF = """    # Ownership proof for ConnectorRank (get-agent-router.com), a directory that checks the MCP doors of this host
    # daily: one token for each of our registry names, one a line. Nothing else reads the file; removing it only
    # makes the directory's "Verified owner" mark lapse.
    location = /.well-known/connectorrank-verify.txt {
        alias /var/www/modelmarket-root/connectorrank-verify.txt;
        default_type text/plain;
    }

"""

SECURITY_TXT = """    # Where to report a security problem (RFC 9116). The file names its own expiry date: renew it before then
    # (tests/test_security_txt.py fails from 30 days before).
    location = /.well-known/security.txt {
        alias /var/www/modelmarket-root/security.txt;
        default_type text/plain;
        charset utf-8;
    }

"""

LEGAL = """    # Terms and privacy policy: written in docs/legal/, built by scripts/build_legal_pages.py, installed in /var/www/modelmarket-root/.
    location ~ ^/(terms|privacy)$ {
        root /var/www/modelmarket-root;
        try_files $uri.html =404;
        charset utf-8;
        expires 1h;
    }
    location ~ ^/(terms|privacy)/$ { return 301 https://modelmarket.dev/$1; }

"""


def patch(text: str) -> tuple[str, list[str]]:
    added = []
    if "$to_apex" not in text:
        if NAME not in text:
            raise SystemExit("the server_name line was not found; nothing changed")
        # The first block that names both hosts is the one that serves the site (on the host: the TLS block).
        text = text.replace(NAME, NAME + ONE_NAME, 1)
        added.append("one host name")
    if "location = /sitemap.xml" not in text:
        if text.count(ROBOTS) != 1:
            raise SystemExit("the robots.txt block was not found once; nothing changed")
        text = text.replace(ROBOTS, ROOT_FILES + ROBOTS)
        added.append("root sitemap and icon")
    if "connectorrank-verify.txt" not in text:
        if text.count(ROBOTS) != 1:
            raise SystemExit("the robots.txt block was not found once; nothing changed")
        text = text.replace(ROBOTS, OWNER_PROOF + ROBOTS)
        added.append("ownership proof file")
    if "security.txt" not in text:
        if text.count(ROBOTS) != 1:
            raise SystemExit("the robots.txt block was not found once; nothing changed")
        text = text.replace(ROBOTS, SECURITY_TXT + ROBOTS)
        added.append("security contact")
    if "(terms|privacy)" not in text:
        if text.count(ROBOTS) != 1:
            raise SystemExit("the robots.txt block was not found once; nothing changed")
        text = text.replace(ROBOTS, LEGAL + ROBOTS)
        added.append("terms and privacy")
    return text, added


if __name__ == "__main__":
    path = Path(sys.argv[1])
    new, added = patch(path.read_text())
    if added:
        path.write_text(new)
    print("added: " + ", ".join(added) if added else "already there")
