#!/usr/bin/env python3
"""Study 9: where remote MCP servers are hosted and whether their TLS offers the post-quantum hybrid group.

Inputs (research data folder): tls.jsonl (probe_tls.py), dns.jsonl and asn.tsv (resolve.py), and the research copy
(hosts with an endpoint that answered with a tool list in the last 14 days = "live"). A host's network is the AS of
its first IPv4 address in sorted order (hosts behind several addresses almost always stay in one AS). Writes
summary.json beside this file.

    .venv/bin/python analyze.py /path/to/histor-research-data
"""
import collections
import json
import sys
from pathlib import Path

import psycopg

R = Path(sys.argv[1])


def provider(as_name: str) -> str:
    n = as_name.upper()
    for key, label in (("CLOUDFLARE", "Cloudflare"), ("AMAZON", "Amazon (AWS)"), ("GOOGLE", "Google"),
                       ("MICROSOFT", "Microsoft (Azure)"), ("HETZNER", "Hetzner"), ("DIGITALOCEAN", "DigitalOcean"),
                       ("OVH", "OVH"), ("HOSTINGER", "Hostinger"), ("FLY", "Fly.io"), ("CONTABO", "Contabo"),
                       ("ORACLE", "Oracle"), ("RAILWAY", "Railway"), ("VULTR", "Vultr"), ("AKAMAI", "Akamai/Linode"),
                       ("LINODE", "Akamai/Linode"), ("FASTLY", "Fastly"), ("VERCEL", "Vercel"), ("NETCUP", "netcup"),
                       ("ALIBABA", "Alibaba"), ("TENCENT", "Tencent")):
        if key in n:
            return label
    return "other" if n else "unmapped"


def main():
    asn = {}
    for line in (R / "asn.tsv").read_text().splitlines()[1:]:
        ip, a, prefix, cc, name = (line.split("\t") + [""] * 5)[:5]
        asn[ip] = (a, cc, name)
    host_net = {}
    for line in (R / "dns.jsonl").read_text().splitlines():
        d = json.loads(line)
        host_net[d["host"]] = asn.get(d["ipv4"][0]) if d["ipv4"] else None
    tls = {json.loads(l)["host"]: json.loads(l) for l in (R / "tls.jsonl").read_text().splitlines()}
    with psycopg.connect("dbname=histor_research") as conn:
        live = {h for (h,) in conn.execute(
            """SELECT DISTINCT lower(split_part(split_part(endpoint,'://',2),'/',1)) FROM targets
               WHERE delisted = 0 AND transport <> 'stdio' AND endpoint LIKE 'https://%%'
                 AND last_ok >= '2026-11-30T14:02:00Z'""")}
        endpoints_per_host = dict(conn.execute(
            """SELECT lower(split_part(split_part(endpoint,'://',2),'/',1)), count(*) FROM targets
               WHERE delisted = 0 AND transport <> 'stdio' AND endpoint LIKE 'https://%%'
                 AND last_ok >= '2026-11-30T14:02:00Z' GROUP BY 1""").fetchall())

    def tls_class(h):
        r = tls.get(h)
        if not r:
            return "not probed"
        if r["classic"]["ok"]:
            return "TLS 1.3 + X25519MLKEM768" if r["hybrid"] and r["hybrid"]["ok"] else "TLS 1.3, classical only"
        if r.get("any_tls") and r["any_tls"]["ok"]:
            return "TLS 1.2 only"
        return "no TLS answer"

    out = {"probed_at": {"tls": "2026-12-14 21:5x-22:10 UTC", "dns": "2026-12-14 ~22:15 UTC"}, "populations": {}}
    for label, hosts in (("all_listed_https_hosts", set(tls)), ("live_hosts", live & set(tls))):
        prov = collections.Counter()
        prov_pq = collections.defaultdict(collections.Counter)
        cls = collections.Counter()
        as_count = collections.Counter()
        cc = collections.Counter()
        for h in hosts:
            net = host_net.get(h)
            p = provider(net[2]) if net else "no address"
            prov[p] += 1
            c = tls_class(h)
            cls[c] += 1
            prov_pq[p][c] += 1
            if net:
                as_count[net[2]] += 1
                cc[net[1]] += 1
        out["populations"][label] = {
            "hosts": len(hosts), "tls": cls.most_common(), "providers": prov.most_common(),
            "provider_tls": {p: dict(v) for p, v in prov_pq.items()},
            "top_as": as_count.most_common(15), "countries": cc.most_common(12),
            "distinct_as": len(as_count),
            "top3_provider_share": round(sum(n for _, n in prov.most_common(3)) / max(1, len(hosts)), 4),
        }
    # Endpoint-weighted view for live hosts (one host can carry many endpoints, e.g. a gateway).
    ep_prov = collections.Counter()
    for h, n in endpoints_per_host.items():
        net = host_net.get(h)
        ep_prov[provider(net[2]) if net else "no address"] += n
    out["live_endpoints_by_provider"] = ep_prov.most_common()
    Path(__file__).with_name("summary.json").write_text(json.dumps(out, indent=1))
    for k, v in out["populations"].items():
        print(k, v["hosts"], v["tls"], v["providers"][:8], v["top3_provider_share"], v["distinct_as"])


if __name__ == "__main__":
    main()
