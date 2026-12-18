"""Aggregate nginx events for this landing page. Read-only. No raw fields leave the host."""
import gzip
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs

PAGE = "/services/transcription"
SOURCES = {
    "blog-transcript", "blog-survey", "blog-sellers", "blog-buyers",
    "devto-transcript", "devto-survey", "devto-sellers", "devto-buyers", "x", "speechischeap", "bluesky", "audio", "services", "podcast", "interview", "widget", "mcp-tools", "market", "argus-chat", "blog-home", "portal", "youtube", "telegram", "community", "partner",
}
CLIPS = {"sample", "custom"}
LINE = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "(GET|POST) (\S+) [^"]*" (\d+) \S+ "[^"]*" "([^"]*)"')
BOT = re.compile(r'bot|crawl|spider|slurp|preview|cardyb|headless|lighthouse|facebookexternalhit|curl|wget|python|go-http|node', re.I)


def classify(method, target, status):
    path, _, query = target.partition("?")
    args = parse_qs(query)
    source = args.get("from", [""])[0]
    source = source if source in SOURCES else "other"
    kind = args.get("kind", [""])[0]
    if re.sub(r"^/services/(ru|es|fr|zh)/", "/services/", path) == PAGE and method == "GET" and status in ("200", "304"):
        return source, "view"
    if path == "/tools/mcp/x402" and method == "POST" and args.get("via") == ["transcription"] and kind in CLIPS:
        return source, "request_" + kind
    if path == PAGE + "/event" and method == "GET" and status == "204":
        action = args.get("action", [""])[0]
        if (action == "quoted" and kind in CLIPS or action == "play" and kind == "sample"
                or action == "copy" and kind in {"mcp", "curl", "python", "request"}):
            return source, action + "_" + kind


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
                if "transcription" not in line:
                    continue
                hit = LINE.match(line)
                if not hit:
                    continue
                ip, stamp, method, target, status, ua = hit.groups()
                event = classify(method, target, status)
                if not event:
                    continue
                day = datetime.strptime(stamp, "%d/%b/%Y:%H:%M:%S %z").astimezone(timezone.utc).date().isoformat()
                if day < "2026-12-16":
                    continue
                audience = "excluded" if ip in own or "mozilla" not in ua.lower() or BOT.search(ua) else "browser"
                counts[(day, audience, *event)] += 1
    print("utc_day audience source event count")
    for key, n in sorted(counts.items()):
        print(*key, n)


if __name__ == "__main__":
    main()
