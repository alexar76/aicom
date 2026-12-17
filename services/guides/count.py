"""Aggregate nginx events for this landing page. Read-only. No raw fields leave the host."""
import gzip
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

PAGE = "/services"
ACTIONS = {
    "home": set(),
    "travel": set(),
    "audio": set(),
    "documents": {"agent402", "halowerk", "ocr-quoted", "ocr-unavailable", "info-command", "ocr-command"},
    "research": {"tavily", "search-command", "citation"},
}
# Keep this script standalone for running on the log host over stdin.
ROUTES = {PAGE if k=="home" else PAGE+"/"+k:k for k in ACTIONS}
ROUTES.update({"/services/esim":"esim", "/services/esim/japan":"japan", "/services/transcription":"transcription"})
for slug in ('france', 'germany', 'indonesia', 'italy', 'portugal', 'south-korea', 'spain', 'thailand', 'turkey', 'uae', 'uk', 'usa'):
    ROUTES[PAGE+"/esim/"+slug] = slug
    ACTIONS[slug] = {"tutu","atli"}
for slug, section in {'srt-to-text': 'audio', 'podcast-transcription-cost': 'audio', 'image-to-pdf': 'documents', 'remove-line-breaks': 'documents', 'clean-tracking-links': 'research', 'compare-text': 'research'}.items():
    ROUTES[PAGE+"/"+section+"/"+slug] = slug
    ACTIONS[slug] = {"copy","download"}
LINE = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "(GET|POST) (\S+) [^"]*" (\d+) \S+ "([^"]*)" "([^"]*)"')
BOT = re.compile(r'bot|crawl|spider|slurp|preview|cardyb|headless|lighthouse|facebookexternalhit|curl|wget|python|go-http|node', re.I)


def classify(method, target, status):
    path, _, query = target.partition("?")
    args = parse_qs(query)
    if method != "GET":
        return
    if status in ("200", "304"):
        if path in ROUTES:
            return ROUTES[path], "view"
    if path == PAGE + "/event" and status == "204":
        section = args.get("page", [""])[0]
        action = args.get("action", [""])[0]
        if action in ACTIONS.get(section, set()):
            return section, action


def source(referrer):
    try:
        host = urlsplit(referrer).hostname
    except ValueError:
        host = None
    if not host:
        return "unknown"
    host = host.removeprefix("www.")
    if host == "modelmarket.dev" or host.endswith(".modelmarket.dev"):
        return "internal"
    if re.fullmatch(r"google[.](?:com|[a-z]{2}|co[.](?:uk|jp|kr|id|th|in)|com[.](?:au|tr|br))",host):
        return "google"
    return {"bing.com":"bing","duckduckgo.com":"duckduckgo","search.yahoo.com":"yahoo",
            "search.yahoo.co.jp":"yahoo","yandex.ru":"yandex","yandex.com":"yandex",
            "search.brave.com":"brave","ecosia.org":"ecosia"}.get(host,"external")


def main():
    own = {"127.0.0.1", "::1"}
    for row in Path("/etc/aicom-demand/own-ips.env").read_text().splitlines():
        if row.startswith("AICOM_OWN_IPS="):
            own.update(x.strip() for x in row.split("=", 1)[1].strip().strip("\"'").split(","))
    counts = Counter()
    for path in Path("/var/log/nginx").glob("access.log*"):
        reader = gzip.open if path.suffix == ".gz" else open
        with reader(path, "rt", errors="ignore") as lines:
            for line in lines:
                if PAGE not in line:
                    continue
                hit = LINE.match(line)
                if not hit:
                    continue
                ip, stamp, method, target, status, referrer, ua = hit.groups()
                event = classify(method, target, status)
                if not event:
                    continue
                day = datetime.strptime(stamp, "%d/%b/%Y:%H:%M:%S %z").astimezone(timezone.utc).date().isoformat()
                if day < "2026-12-17":
                    continue
                audience = "excluded" if ip in own or "mozilla" not in ua.lower() or BOT.search(ua) else "browser"
                counts[(day, audience, *event, source(referrer) if event[1]=="view" else "-")] += 1
    print("utc_day audience section event referrer count")
    for key, n in sorted(counts.items()):
        print(*key, n)


if __name__ == "__main__":
    main()
