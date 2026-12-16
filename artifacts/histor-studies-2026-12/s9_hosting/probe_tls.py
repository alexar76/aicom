#!/usr/bin/env python3
"""TLS probe for study 9: which key exchange each MCP host's TLS 1.3 handshake picks.

For every host in hosts.txt (one hostname per line) it runs two handshakes with OpenSSL 3.6:
  1. classic   -- the client offers X25519 and P-256 only; proves the host answers TLS at all;
  2. hybrid    -- the client offers ONLY X25519MLKEM768; a completed handshake means the host supports
                  the post-quantum hybrid group, a handshake failure means it does not;
  3. any_tls   -- only when (1) failed for a reason other than DNS or timeout: any TLS version, to tell
                  TLS-1.2-only hosts from hosts that do not answer TLS.
No HTTP request is sent and nothing is read past the handshake. Output: one JSON line per host.

    python3 probe_tls.py hosts.txt > tls.jsonl
"""
import asyncio
import json
import re
import sys
import time

OPENSSL = "/opt/homebrew/opt/openssl@3/bin/openssl"
CONCURRENCY = 48
TIMEOUT_S = 10


async def handshake(host: str, groups: str, tls13: bool = True) -> dict:
    name, _, port = host.partition(":")  # "host" or "host:port"
    cmd = [OPENSSL, "s_client", "-connect", f"{name}:{port or 443}", "-servername", name, "-groups", groups,
           *(["-tls1_3"] if tls13 else []), "-brief", "-verify_quiet"]
    try:
        proc = await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.DEVNULL,
                                                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        out, _ = await asyncio.wait_for(proc.communicate(), TIMEOUT_S)
    except asyncio.TimeoutError:
        try:
            proc.kill()
        except Exception:
            pass
        return {"ok": False, "error": "timeout"}
    text = out.decode("utf-8", "replace")
    group = re.search(r"Negotiated TLS1\.3 group: (\S+)", text) or re.search(r"(?:Peer|Server) Temp Key: ([^,\n]+)", text)
    proto = re.search(r"Protocol version: (\S+)", text)
    ok = bool(proto) or bool(group)
    res = {"ok": ok}
    if proto:
        res["protocol"] = proto.group(1)
    if group:
        res["group"] = group.group(1).strip()
    if not ok:
        err = re.search(r"(alert [a-z ]+|handshake failure|Connection refused|Name or service not known|"
                        r"nodename nor servname|wrong version number|unexpected eof|no protocols available|"
                        r"connect:errno=\d+|Operation timed out)", text)
        res["error"] = err.group(1) if err else text.strip().splitlines()[-1][:120] if text.strip() else "no output"
    return res


async def probe(host: str, sem: asyncio.Semaphore) -> dict:
    async with sem:
        classic = await handshake(host, "X25519:P-256")
        hybrid = await handshake(host, "X25519MLKEM768") if classic["ok"] else None
        older = None
        if not classic["ok"] and classic.get("error") not in ("nodename nor servname", "timeout"):
            older = await handshake(host, "X25519:P-256:P-384", tls13=False)
        return {"host": host, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "classic": classic,
                "hybrid": hybrid, "any_tls": older}


async def main(path: str) -> None:
    hosts = [h.strip() for h in open(path) if h.strip()]
    sem = asyncio.Semaphore(CONCURRENCY)
    for fut in asyncio.as_completed([probe(h, sem) for h in hosts]):
        print(json.dumps(await fut), flush=True)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
