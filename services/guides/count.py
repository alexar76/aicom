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
ROUTES["/services/podcast-catalogue"] = "podcast-catalogue"
ENGLISH_ONLY = {"/services/podcast-catalogue"}   # no language editions yet (2026-12-19)
for slug in ('france', 'germany', 'indonesia', 'italy', 'netherlands', 'portugal', 'south-korea', 'spain', 'thailand', 'turkey', 'uae', 'uk', 'usa',
             'india', 'saudi-arabia', 'pakistan', 'rwanda', 'bhutan', 'timor-leste', 'dominica', 'tajikistan', 'south-africa', 'guinea-bissau', 'morocco', 'french-guiana', 'hungary', 'malawi', 'martinique', 'canada', 'azerbaijan', 'kazakhstan', 'mozambique', 'hong-kong', 'vietnam', 'argentina', 'peru', 'china'):
    ROUTES[PAGE+"/esim/"+slug] = slug
    ACTIONS[slug] = {"tutu","atli"}
for slug, section in {'srt-to-text': 'audio', 'podcast-transcription-cost': 'audio', 'image-to-pdf': 'documents', 'remove-line-breaks': 'documents', 'clean-tracking-links': 'research', 'compare-text': 'research'}.items():
    ROUTES[PAGE+"/"+section+"/"+slug] = slug
    ACTIONS[slug] = {"copy","download"}
for name, group in {'scan-to-text':'documents','pdf-info':'documents','prepaid-budget':'travel','web-search':'research','interview-transcription':'audio'}.items():
    ROUTES[PAGE+'/'+group+'/'+name]=name
    ACTIONS[name]=ACTIONS[group] | {'ocr-local','pdf-local','copy','external-search','laso'}
ROUTES[PAGE+'/widgets']='widgets'
ROUTES[PAGE+'/freight/carrier-authority-check']='carrier-authority-check'
ACTIONS['carrier-authority-check']={'carrier-request','carrier-quoted','carrier-unavailable','carrier-official','carrier-command','carrier-payment-instructions'}
ROUTES[PAGE+'/esim/pay-with-usdt']='pay-with-usdt'
ACTIONS['pay-with-usdt']={'tutu','atli','estimate','usdt-rules'}|{'usdt-'+k for k in ('cryptorefills','esimwithcrypto','cypher','buyukesim','roamzy','anonesim')}
BASE_ROUTES = ROUTES.copy()
for lang in ('ru','es','fr','zh'):
    ROUTES.update({PAGE+'/'+lang+path.removeprefix(PAGE):key for path,key in BASE_ROUTES.items() if path not in ENGLISH_ONLY})
# Entry channels, the same list as in funnel.py and portal.js.
PLACEMENTS = set(
    "school metis portal market examples free-tools mcp-tools argus-chat community widget widget-not-so-innocents-japan partner "
    "telegram youtube pinterest bluesky x qiita kaggle speechischeap saascity "
    "shop-home shop-country shop-jp hestia operator-kit kit-integrations kit-cases "
    "blog-home blog-kit blog-argus blog-prices blog-bus blog-refund blog-transcript blog-sellers blog-survey blog-buyers "
    "devto-kit devto-argus devto-prices devto-pilots devto-bus devto-refund devto-survey devto-transcript "
    "devto-sellers devto-buyers japan-guide podcast-quote share freight-booker freight-majana freight-izy freight-dci freight-loadlinkers freight-blog freight-devto freight-bluesky freight-linkedin freight-partner".split()
)


def placement(target, section):
    if section == "japan":
        return "-"
    args = parse_qs(target.partition("?")[2], keep_blank_values=True)
    # Our own links keep the entry channel in ch; the outside link has it in from.
    for key in ("ch", "from"):
        values = args.get(key, [])
        if len(values) == 1 and values[0] in PLACEMENTS:
            return values[0]
    return "-"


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
                lang = re.match(r'^/services/(ru|es|fr|zh)(?:/|[?]|$)',target)
                locale = lang[1] if lang else 'en'
                if event[1] != 'view':
                    value = parse_qs(target.partition('?')[2]).get('lang',['en'])[0]
                    locale = value if value in ('ru','es','fr','zh') else 'en'
                counts[(day, audience, locale, *event, source(referrer) if event[1]=="view" else "-", placement(target, event[0]))] += 1
    print("utc_day audience language section event referrer placement count")
    for key, n in sorted(counts.items()):
        print(*key, n)


if __name__ == "__main__":
    main()
