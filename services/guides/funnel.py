"""One funnel for every seller the portal sends visitors to, by entry channel.

Read-only over the nginx access log. Prints counts of fixed labels only; no address, URL, user agent
or referrer leaves the host. Standalone, so it runs on the log host over stdin:

    ssh -o BatchMode=yes factory-vps 'nice -n 15 python3 - 2026-12-17 2026-12-22' < services/guides/funnel.py

The two arguments are the first and the last UTC day, both optional.

A count is a count of requests. It names no visitor, joins no sessions and proves no payment.
With --yesterday --json FILE it writes the finished day's totals for the daily digest instead.
"""
import argparse
import gzip
import json
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs

# Entry channels: the label an outside link carries in from. The pages keep it in ch on their own links.
# The same list is in portal.js, transcription-landing/app.js and japan-esim/app.js; test_funnel.py compares them.
CHANNELS = set(
    "school metis portal market examples free-tools mcp-tools argus-chat community widget widget-not-so-innocents-japan partner "
    "telegram youtube pinterest bluesky x qiita kaggle speechischeap saascity "
    "shop-home shop-country shop-jp hestia operator-kit kit-integrations kit-cases "
    "blog-home blog-kit blog-argus blog-prices blog-bus blog-refund blog-transcript blog-sellers blog-survey blog-buyers "
    "devto-kit devto-argus devto-prices devto-pilots devto-bus devto-refund devto-survey devto-transcript "
    "devto-sellers devto-buyers japan-guide podcast-quote share freight-booker freight-majana freight-izy freight-dci freight-loadlinkers freight-blog freight-devto freight-bluesky freight-linkedin freight-partner".split()
)
YOUTUBE_LANDINGS = {
    "japan-activation": "esim/japan", "korea-data": "esim/south-korea", "france-eight-days": "esim/france",
    "podcast-media-link": "transcription", "private-voice-memo": "audio/interview-transcription",
    "receipt-ocr": "documents/scan-to-text", "pdf-submission": "documents/pdf-info",
    "official-source-search": "research/web-search", "prepaid-fare": "travel/prepaid-budget",
    "subtitle-cleanup": "audio/srt-to-text",
}
# Labels our own pages put in from on a link to an offer page: the last step before it.
STEPS = {"services", "travel", "destinations", "audio", "podcast", "interview", "prepaid", "japan-guide", "podcast-quote"}

COUNTRIES = ("france germany indonesia italy netherlands portugal south-korea spain thailand turkey uae uk usa "
             "india saudi-arabia pakistan rwanda bhutan timor-leste dominica tajikistan south-africa guinea-bissau morocco french-guiana hungary malawi martinique canada azerbaijan kazakhstan mozambique hong-kong vietnam argentina peru china").split()
PAGES = {"": "portal", "widgets": "portal", "embed/esim": "travel", "embed/transcription": "audio",
         "podcast-catalogue": "audio",
         "travel": "travel", "esim": "travel", "esim/japan": "travel", "travel/prepaid-budget": "travel",
         "esim/pay-with-usdt": "travel",
         "audio": "audio", "transcription": "audio", "documents": "documents", "research": "research"}
PAGES.update({"esim/" + c: "travel" for c in COUNTRIES})
PAGES.update({"audio/" + k: "audio" for k in ("srt-to-text", "podcast-transcription-cost", "interview-transcription")})
PAGES.update({"documents/" + k: "documents" for k in ("image-to-pdf", "remove-line-breaks", "scan-to-text", "pdf-info")})
PAGES.update({"research/" + k: "research" for k in ("clean-tracking-links", "compare-text", "web-search")})
PAGES["freight/carrier-authority-check"] = "freight"
# A page that shows a seller's price. Every other page is a free tool or a guide.
OFFERS = {"transcription", "esim/japan", "esim/pay-with-usdt", "freight/carrier-authority-check", *("esim/" + c for c in COUNTRIES)}
KEYS = {(page.split("/")[-1] or "home"): page for page in PAGES if not page.startswith("embed/")}

# Actions of /services/event: seller and stage. A seller's name means the click or the price was that seller's.
ACTIONS = {
    "tutu": ("tutu", "handoff"), "atli": ("atli", "handoff"), "halowerk": ("halowerk", "handoff"),
    "agent402": ("agent402", "handoff"), "tavily": ("tavily", "handoff"), "laso": ("laso", "handoff"),
    "ocr-quoted": ("halowerk", "price_shown"), "ocr-unavailable": ("halowerk", "price_failed"),
    "ocr-command": ("halowerk", "use"), "info-command": ("agent402", "use"), "search-command": ("tavily", "use"),
    "carrier-request": ("nibiashara", "price_request"), "carrier-quoted": ("nibiashara", "price_shown"),
    "carrier-unavailable": ("nibiashara", "price_failed"), "carrier-official": ("-", "use"),
    "carrier-command": ("nibiashara", "use"), "carrier-payment-instructions": ("nibiashara", "handoff"),
    # The shops that take USDT (2026-12-24). They know nothing of us: a click is all we can count.
    **{"usdt-" + k: (k, "handoff") for k in ("cryptorefills", "esimwithcrypto", "cypher", "buyukesim", "roamzy", "anonesim")},
    "usdt-rules": ("-", "use"),
    **{k: ("-", "use") for k in ("citation", "copy", "download", "ocr-local", "pdf-local", "external-search",
                                 "share-trip", "estimate")},
}

LINE = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "(GET|POST) (\S+) [^"]*" (\d+) \S+ "[^"]*" "([^"]*)"')
BOT = re.compile(r'bot|crawl|spider|slurp|preview|cardyb|headless|lighthouse|facebookexternalhit|curl|wget|python|go-http|node', re.I)
ASSET = re.compile(r"/services/[A-Za-z0-9./-]+\.(?:js|mjs|css)")
# Different portal pages in one UTC day from one address and user agent, from which a visit is a sweep.
SWEEP = 10
PORTAL = re.compile(r"/services(?:/(?:ru|es|fr|zh))?(?:/(.+))?")


def one(args, key):
    values = args.get(key, [])
    return values[0] if len(values) == 1 else ""


def labels(args):
    """Entry channel and the way to this page: entry (the outside link itself), a step label, or nav."""
    ch, source = one(args, "ch"), one(args, "from")
    channel = ch if ch in CHANNELS else source if source in CHANNELS else "-"
    if source in STEPS:
        return channel, source
    if ch in CHANNELS:
        return channel, "nav"
    return channel, "entry" if source in CHANNELS else "-"


def classify(method, target, status):
    """(channel, via, area, seller, stage, detail) of one request, or None."""
    path, _, query = target.partition("?")
    args = parse_qs(query, keep_blank_values=True)
    channel, via = labels(args)
    kind = one(args, "kind")
    placement = one(args, "placement")
    suffix = "." + placement if placement in ("card", "recommendation", "table", "faq") else ""
    if path == "/tools/mcp/x402":
        if method == "POST" and one(args, "via") == "transcription" and kind in ("sample", "custom"):
            return channel, via, "audio", "speech-is-cheap", "price_request", kind
        return None
    if method != "GET":
        return None
    quote = re.fullmatch(r"/ai-market/v2/external-services/(tutu|atli)-esim/quote", path)
    if quote:
        mode = one(args, "mode")
        if one(args, "via") == "japan" and mode in ("auto", "refresh"):
            return channel, via, "travel", quote[1], "price_request", mode
        return None
    if path == "/services/transcription/event" and status == "204":
        action = one(args, "action")
        stage = {("quoted", "sample"): "price_shown", ("quoted", "custom"): "price_shown", ("play", "sample"): "use",
                 ("copy", "request"): "handoff", ("copy", "mcp"): "use", ("copy", "curl"): "use",
                 ("copy", "python"): "use", ("share", "page"): "use",
                 # The provider's own pages for a person: the free clip page and the plan paid by card.
                 ("outbound", "free"): "handoff", ("outbound", "pricing"): "handoff"}.get((action, kind))
        if stage:
            return channel, via, "audio", "speech-is-cheap", stage, kind if action == "quoted" else action + "-" + kind
        return None
    if path == "/services/podcast-catalogue/event" and status == "204":
        # What a whole podcast would cost (2026-12-19): the estimate is the price shown, Speech is Cheap's pages the
        # handoff, a search or a shared card a use of the tool.
        stage = {("result", "catalogue"): "price_shown", ("outbound", "free"): "handoff",
                 ("outbound", "pricing"): "handoff", ("share", "card"): "use", ("search", "name"): "use",
                 ("episode", "quote"): "use"}.get(
            (one(args, "action"), kind))
        if stage:
            return channel, via, "audio", "speech-is-cheap", stage, "catalogue-" + one(args, "action")
        return None
    if path == "/services/esim/japan/event" and status == "204":
        if one(args, "action") == "estimate" and one(args, "provider") == "-":
            return channel, via, "travel", "-", "use", "esim/japan"
        stage = {"ready": "price_shown", "unavailable": "price_failed", "outbound": "handoff"}.get(one(args, "action"))
        if stage and one(args, "provider") in ("tutu", "atli"):
            return channel, via, "travel", one(args, "provider"), stage, "japan" + (suffix if stage == "handoff" else "")
        return None
    if path == "/services/event" and status == "204":
        page, action = KEYS.get(one(args, "page")), ACTIONS.get(one(args, "action"))
        if page is None or not action:
            return None
        # A page event carries the channel in from and says nothing about the way to the page.
        return channel, "-", PAGES[page], action[0], action[1], (page or "home") + (suffix if action[0] in ("tutu", "atli") else "")
    hit = PORTAL.fullmatch(path)
    if hit and status in ("200", "304") and (hit[1] or "") in PAGES:
        page = hit[1] or ""
        seller = {"transcription":"speech-is-cheap","freight/carrier-authority-check":"nibiashara"}.get(page,"-")
        return channel, via, PAGES[page], seller, "offer" if page in OFFERS else "view", page or "home"
    return None


def count(lines, own=(), since="2026-12-16", until="9999-12-31"):
    """Counts by (day, audience, channel, via, area, seller, stage, detail).

    Audience: excluded (our own address, or a client that names itself a bot), no-script (a browser-like user
    agent that loaded none of the pages' scripts or styles that day and sent no page event: a fetcher that does
    not draw the page), sweep (drew pages and opened SWEEP or more different ones that day: a crawler that runs
    scripts, or a test run; it keeps the label of the link it started from on every page, so it would pass for a
    channel), browser (the rest). Addresses and user agents are held in memory for the pairing only."""
    counts, rows, drew, opened = Counter(), [], set(), {}
    for line in lines:
        if "/services" not in line and "via=" not in line:
            continue
        hit = LINE.match(line)
        if not hit:
            continue
        ip, stamp, method, target, status, agent = hit.groups()
        event = classify(method, target, status)
        asset = not event and status in ("200", "304") and ASSET.fullmatch(target.partition("?")[0])
        if not event and not asset:
            continue
        day = datetime.strptime(stamp, "%d/%b/%Y:%H:%M:%S %z").astimezone(timezone.utc).date().isoformat()
        if not since <= day <= until:
            continue
        if ip in own or "mozilla" not in agent.lower() or BOT.search(agent):
            if event:
                counts[(day, "excluded", *event)] += 1
            continue
        who = (day, ip, agent)
        # Only a page that ran its scripts asks for them, reports an event or requests a price.
        if asset or event[4] not in ("view", "offer"):
            drew.add(who)
        if event:
            video = ""
            if event[4] in ("view", "offer"):
                opened.setdefault(who, set()).add(event[5])
                if event[0] == "youtube":
                    label = one(parse_qs(target.partition("?")[2], keep_blank_values=True), "utm_content")
                    if YOUTUBE_LANDINGS.get(label) == event[5]:
                        video = label
            rows.append((who, event, video))
    for who, event, video in rows:
        audience = "no-script" if who not in drew else "sweep" if len(opened.get(who, ())) >= SWEEP else "browser"
        counts[(who[0], audience, *event)] += 1
        if video and audience == "browser":
            counts[(who[0], audience, "youtube", "entry", event[2], "-", "video_entry", video)] += 1
    return counts


def totals(counts):
    """Browser rows of the whole period: views by channel and area, steps by seller and channel."""
    pages, sellers, other = Counter(), Counter(), Counter()
    for (_, audience, channel, _, area, seller, stage, detail), n in counts.items():
        if audience != "browser":
            other[audience] += n if stage in ("view", "offer") else 0
        elif stage in ("view", "offer"):
            pages[(channel, area, stage)] += n
        elif seller != "-" and stage != "use":
            # Japan asks both sellers for a price whenever the page opens. That is not a visitor's request.
            sellers[(seller, channel, "auto" if detail == "auto" else stage)] += n
    return pages, sellers, other


SELLER_COLUMNS = ("price_request", "auto", "price_shown", "price_failed", "handoff")


def video_entries(counts):
    entries = Counter()
    for (_, audience, _, _, _, _, stage, detail), n in counts.items():
        if audience == "browser" and stage == "video_entry":
            entries[detail] += n
    return [{"video": video, "views": views} for video, views in sorted(entries.items())]


def tool_uses(counts):
    entries = Counter()
    for (_, audience, channel, _, _, _, stage, detail), n in counts.items():
        if audience == "browser" and stage == "use":
            entries[channel, detail] += n
    return [{"channel": channel, "tool": detail, "actions": actions}
            for (channel, detail), actions in sorted(entries.items())]


def render(counts):
    out = ["utc_day audience channel via area seller stage detail count"]
    out += [" ".join((*key, str(n))) for key, n in sorted(counts.items())]
    pages, sellers, other = totals(counts)
    out += ["", "browser views by channel, whole period", "channel area view offer"]
    out += [f"{c} {a} {pages[(c, a, 'view')]} {pages[(c, a, 'offer')]}" for c, a in sorted({k[:2] for k in pages})]
    out += ["", "browser steps by seller and channel, whole period", "seller channel asked auto shown failed handoff"]
    out += [" ".join((s, c, *(str(sellers[(s, c, k)]) for k in SELLER_COLUMNS))) for s, c in sorted({k[:2] for k in sellers})]
    out += ["", f"page views left out of the totals: no-script {other['no-script']}, sweep {other['sweep']}, "
                f"excluded {other['excluded']}"]
    videos = video_entries(counts)
    if videos:
        out += ["", "YouTube landing views by video, whole period", "video views"]
        out += [f"{video['video']} {video['views']}" for video in videos]
    uses = tool_uses(counts)
    if uses:
        out += ["", "Browser tool actions by channel, whole period", "channel tool actions"]
        out += [f"{row['channel']} {row['tool']} {row['actions']}" for row in uses]
    return "\n".join(out)


def summary(counts, day):
    """One day for the daily digest: fixed labels and numbers only."""
    pages, sellers, other = totals(counts)
    return {"type": "aicom.portal-funnel/v1", "day": day,
            "views": [{"channel": c, "area": a, "view": pages[(c, a, "view")], "offer": pages[(c, a, "offer")]}
                      for c, a in sorted({k[:2] for k in pages})],
            "sellers": [{"seller": s, "channel": c, "asked": sellers[(s, c, "price_request")], "auto": sellers[(s, c, "auto")],
                         "shown": sellers[(s, c, "price_shown")], "failed": sellers[(s, c, "price_failed")],
                         "handoff": sellers[(s, c, "handoff")]} for s, c in sorted({k[:2] for k in sellers})],
            "videoEntries": video_entries(counts),
            "toolUses": tool_uses(counts),
            "noScriptViews": other["no-script"], "sweepViews": other["sweep"], "excludedViews": other["excluded"]}


def log_lines(folder):
    for path in sorted(Path(folder).glob("access.log*")):
        reader = gzip.open if path.suffix == ".gz" else open
        with reader(path, "rt", errors="ignore") as lines:
            yield from lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("since", nargs="?", default="2026-12-16", help="first UTC day")
    parser.add_argument("until", nargs="?", default="9999-12-31", help="last UTC day")
    parser.add_argument("--yesterday", action="store_true", help="the finished UTC day only")
    parser.add_argument("--json", type=Path, help="write that period's totals here instead of printing the table")
    parser.add_argument("--logs", default="/var/log/nginx")
    parser.add_argument("--own", type=Path, default=Path("/etc/aicom-demand/own-ips.env"))
    args = parser.parse_args(argv)
    if args.yesterday:
        args.since = args.until = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
    own = {"127.0.0.1", "::1"}
    for row in args.own.read_text().splitlines():
        if row.startswith("AICOM_OWN_IPS="):
            own.update(x.strip() for x in row.split("=", 1)[1].strip().strip("\"'").split(","))
    counts = count(log_lines(args.logs), own, args.since, args.until)
    if args.json:
        temporary = args.json.with_suffix(".tmp")
        temporary.write_text(json.dumps(summary(counts, args.since if args.since == args.until else args.since + ".." + args.until),
                                        ensure_ascii=False, indent=1) + "\n")
        temporary.replace(args.json)
    else:
        print(render(counts))


if __name__ == "__main__":
    main()
