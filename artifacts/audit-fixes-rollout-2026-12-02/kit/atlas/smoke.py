"""Run inside the new image, no network: the middleware marks only an anonymous read as public."""
import asyncio
import os

# The image declares its ATLAS_* settings empty (compose fills them); empty strings do not parse as numbers.
for _k in [k for k, v in os.environ.items() if k.startswith("ATLAS_") and v == ""]:
    del os.environ[_k]

from starlette.requests import Request
from starlette.responses import Response

import atlas.main as m


def req(method, path, headers=None, query=b""):
    return Request({"type": "http", "method": method, "path": path, "raw_path": path.encode(), "query_string": query,
                    "headers": [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()],
                    "client": ("203.0.113.9", 1234), "server": ("t", 80), "scheme": "http", "http_version": "1.1"})


async def nxt(_request):
    return Response("{}", media_type="application/json")


async def main():
    cases = [("GET", {}, b"", "public"), ("HEAD", {}, b"", "public"), ("POST", {}, b"", "private"),
             ("GET", {"Authorization": "Bearer t"}, b"", "private"), ("GET", {"X-Atlas-Token": "t"}, b"", "private"),
             ("GET", {"X-Atlas-Watchbox-Token": "t"}, b"", "private"), ("GET", {"Cookie": "a=b"}, b"", "private"),
             ("GET", {}, b"token=t", "private")]
    for method, headers, query, want in cases:
        r = await m.rate_limit_middleware(req(method, "/api/v1/monitor", headers, query), nxt)
        cc = r.headers["Cache-Control"]
        if want == "public":
            vary = {v.strip().lower() for v in r.headers.get("Vary", "").split(",")}
            assert cc.startswith("public") and {"authorization", "x-atlas-token", "x-atlas-watchbox-token"} <= vary, (method, cc, vary)
        else:
            assert cc == "private, no-store", (method, headers, query, cc)
    r = await m.rate_limit_middleware(req("GET", "/health"), nxt)
    assert "Cache-Control" not in r.headers or not r.headers["Cache-Control"].startswith("private"), r.headers
    print("atlas smoke ok:", len(cases), "cases")


asyncio.run(main())
