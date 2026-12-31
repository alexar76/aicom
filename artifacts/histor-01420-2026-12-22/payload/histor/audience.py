"""Which listed servers are meant for Chinese readers, for the Chinese page (/zh) and the Chinese desk's server list.

A server counts when its registry title or description has Chinese characters and no Japanese kana, or when its
endpoint's host is under ``.cn``. The rule reads what the publisher wrote and where the server runs. It does not
judge the server.

On a copy of the live database from 2026-12-14, 629 of 131,356 listed servers matched: 546 by text and 83 by a
``.cn`` host only.
Japanese descriptions also use Han characters, so 161 with kana stay out. Servers from Taiwan and Hong Kong
written in traditional characters stay in, because Chinese readers read them too.

``matches`` is the rule. ``sql`` gives the same condition for a query. On SQLite (tests) a host followed directly by
``?`` or ``#`` is missed, so callers that list servers also check each row with ``matches``.
"""

from __future__ import annotations

import re
from typing import Any

HAN = re.compile(r"[\u4e00-\u9fff]")
KANA = re.compile(r"[\u3040-\u30ff]")
# Scheme, optional user part, a host ending in .cn, optional port, then the end or the path.
CN_HOST = re.compile(r"^[a-z][a-z0-9+.-]*://(?:[^/@?#]*@)?[^/:?#@]*\.cn(?::\d+)?(?:[/?#]|$)", re.IGNORECASE)


def matches(title: Any, description: Any, endpoint: Any) -> bool:
    text = f"{title or ''} {description or ''}"
    if HAN.search(text) and not KANA.search(text):
        return True
    return bool(CN_HOST.match(str(endpoint or "")))


def sql(backend: str) -> str:
    """A WHERE / ORDER BY condition over the targets table (fixed text, no parameters)."""
    text = "(COALESCE(title, '') || ' ' || COALESCE(description, ''))"
    if backend == "postgresql":
        # No literal "?": histor.db turns every one into a placeholder. \x3f is the character "?" to the regex
        # and {0,1} is the optional quantifier.
        return (f"(({text} ~ '[\u4e00-\u9fff]' AND {text} !~ '[\u3040-\u30ff]') "
                r"OR endpoint ~* '^[a-z][a-z0-9+.-]*://([^/@\x3f#]*@){0,1}[^/:\x3f#@]*\.cn(:[0-9]+){0,1}([/\x3f#]|$)')")
    # SQLite has no regular expressions: the host is what lies between "://" and the first "/".
    rest = "substr(LOWER(endpoint), instr(endpoint, '://') + 3)"
    host = f"(CASE WHEN instr({rest}, '/') > 0 THEN substr({rest}, 1, instr({rest}, '/') - 1) ELSE {rest} END)"
    return (f"(({text} GLOB '*[\u4e00-\u9fff]*' AND {text} NOT GLOB '*[\u3040-\u30ff]*') "
            f"OR {host} LIKE '%.cn' OR {host} LIKE '%.cn:%')")
