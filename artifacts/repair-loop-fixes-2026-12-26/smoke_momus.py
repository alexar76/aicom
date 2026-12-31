"""Run inside the new image without a network: a helper that hands the URL back when the lookup fails is a finding."""
import inspect
import momus.app, momus.engine.remediation  # noqa: F401  the modules the service is built from import
from momus.codescan import vulnetix_classes as v
from momus.targets import code
SRC = '''
import socket
from urllib.parse import urlsplit, urlunsplit
def _pin(url):
    parts = urlsplit(url); host = parts.hostname or ""
    try:
        infos = socket.getaddrinfo(host, 443)
    except OSError:
        ON_FAILURE
    addrs = [i[4][0] for i in infos]
    if not addrs or any(_non_public(a) for a in addrs):
        raise ValueError("refused")
    return urlunsplit((parts.scheme, addrs[0], parts.path, parts.query, "")), {"Host": host}, {"sni_hostname": host}
'''
def rules(source):
    return {f.rule for f in v.scan_file("pkg/x.py", source)}
assert rules(SRC.replace("ON_FAILURE", "return url, {}, {}")) == {"VX-918-UNPINNED-RETURN"}
assert rules(SRC.replace("ON_FAILURE", "raise")) == set()
assert "added_by_candidate" in inspect.getsource(code)
print("SMOKE-OK momus")
