#!/usr/bin/env python3
"""Study 9: resolve each MCP host to its IPv4 addresses (system resolver), then map addresses to their origin AS
with Team Cymru's bulk whois (whois.cymru.com:43, "begin/verbose/.../end"), which answers AS number, BGP prefix,
country and AS name for each address.

    python3 resolve.py hosts.txt dns.jsonl asn.tsv
"""
import concurrent.futures as cf
import json
import socket
import sys
import time


def resolve(host):
    name = host.split(":")[0]
    try:
        infos = socket.getaddrinfo(name, 443, socket.AF_INET, socket.SOCK_STREAM)
        return host, sorted({i[4][0] for i in infos}), None
    except OSError as e:
        return host, [], type(e).__name__


def cymru(ips):
    out = {}
    for i in range(0, len(ips), 5000):
        chunk = ips[i:i + 5000]
        query = "begin\nverbose\n" + "\n".join(chunk) + "\nend\n"
        s = socket.create_connection(("whois.cymru.com", 43), timeout=120)
        s.sendall(query.encode())
        buf = b""
        while True:
            part = s.recv(65536)
            if not part:
                break
            buf += part
        s.close()
        for line in buf.decode("utf-8", "replace").splitlines():
            cols = [c.strip() for c in line.split("|")]
            if len(cols) >= 7 and cols[0].isdigit():
                out[cols[1]] = {"asn": cols[0], "prefix": cols[2], "cc": cols[3], "as_name": cols[6]}
            elif len(cols) >= 7 and cols[0] == "NA":
                out[cols[1]] = {"asn": "NA", "prefix": "", "cc": "", "as_name": ""}
        time.sleep(2)
    return out


def main(hosts_path, dns_out, asn_out):
    hosts = [h.strip() for h in open(hosts_path) if h.strip()]
    ips = set()
    with cf.ThreadPoolExecutor(64) as pool, open(dns_out, "w") as f:
        for host, addrs, err in pool.map(resolve, hosts):
            f.write(json.dumps({"host": host, "ipv4": addrs, "error": err}) + "\n")
            ips.update(addrs)
    table = cymru(sorted(ips))
    with open(asn_out, "w") as f:
        f.write("ip\tasn\tprefix\tcc\tas_name\n")
        for ip in sorted(ips):
            r = table.get(ip, {"asn": "", "prefix": "", "cc": "", "as_name": ""})
            f.write(f"{ip}\t{r['asn']}\t{r['prefix']}\t{r['cc']}\t{r['as_name']}\n")
    print(len(hosts), "hosts", len(ips), "addresses", len(table), "mapped", file=sys.stderr)


if __name__ == "__main__":
    main(*sys.argv[1:4])
