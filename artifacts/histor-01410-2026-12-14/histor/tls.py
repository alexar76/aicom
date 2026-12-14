"""One TLS client context for every outbound read.

httpx builds a new ``ssl.SSLContext`` for each ``httpx.Client`` that is not handed one, and building it loads the
whole CA bundle (``load_verify_locations``) while holding the GIL. HISTOR opens a client per read (cards, robots.txt,
the MCP observation itself), so on 2026-12-13 a 60-second profile of the nightly crawl found 28 % of all samples in
``ssl.create_default_context``; the crawl and the remote lane share one process, and remote runs slowed from 2–3 s to
15–18 s. An ``SSLContext`` is safe to share between threads, so the context is built once here and passed as
``verify=``.

The context is the one httpx 0.28 would build (``create_ssl_context(verify=True)``): ``SSL_CERT_FILE`` or
``SSL_CERT_DIR`` when set, otherwise certifi's bundle. httpcore sets ALPN on the context before each connection; every
caller here speaks HTTP/1.1, so that write is always the same value. A client that needs HTTP/2 or a client
certificate must build its own context instead.
"""

from __future__ import annotations

import os
import ssl
import threading

_lock = threading.Lock()
_context: ssl.SSLContext | None = None


def _build() -> ssl.SSLContext:
    if os.environ.get("SSL_CERT_FILE"):
        return ssl.create_default_context(cafile=os.environ["SSL_CERT_FILE"])
    if os.environ.get("SSL_CERT_DIR"):
        return ssl.create_default_context(capath=os.environ["SSL_CERT_DIR"])
    import certifi

    return ssl.create_default_context(cafile=certifi.where())


def client_context() -> ssl.SSLContext:
    """The shared verifying client context, built on first use."""
    global _context
    context = _context
    if context is None:
        with _lock:
            if _context is None:
                _context = _build()
            context = _context
    return context
