#!/usr/bin/env python3
"""Add the optional include of the referrer-summary snippet to a site's TLS server block (used by install_referrers.sh).

    nginx_include.py <nginx site file> <server name>

The line goes right after the ``server_name`` line of the first ``server`` block that names the site and listens on
443. A file that already has the include is left as it is (exit 0, prints "present"); a file with no such block is
left as it is too (exit 1). The caller keeps a copy and runs ``nginx -t``.
"""

from __future__ import annotations

import re
import sys

INCLUDE = "include /etc/nginx/snippets/aicom-referrers.con[f];"
COMMENT = ("# Yesterday's outside referrers for the outside-signals collector (multica/signals-watch): host-local "
           "snippet, optional mask.")


def add_include(text: str, site: str) -> str | None:
    """The text with the include added, the same text if it is there already, None if no TLS block names the site."""
    if "snippets/aicom-referrers" in text:
        return text
    starts = [m.start() for m in re.finditer(r"(?m)^server\s*\{", text)]
    for i, start in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else len(text)
        body = text[start:end]
        name = re.search(r"(?m)^([ \t]*)server_name\s[^;]*(?<![\w.-])" + re.escape(site) + r"(?![\w.-])[^;]*;[^\n]*\n", body)
        if name and re.search(r"(?m)^\s*listen\s[^;]*\b443\b", body):
            at = start + name.end()
            indent = name.group(1)
            return text[:at] + f"{indent}{COMMENT}\n{indent}{INCLUDE}\n" + text[at:]
    return None


def main(argv: list[str]) -> int:
    path, site = argv
    with open(path, encoding="utf-8") as stream:
        text = stream.read()
    new = add_include(text, site)
    if new is None:
        print(f"no TLS server block names {site} in {path}", file=sys.stderr)
        return 1
    if new == text:
        print("present")
        return 0
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(new)
    print("added")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
