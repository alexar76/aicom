# Price a podcast's back catalogue from its public RSS feed. Python 3.9+, standard library only.
#   python3 example.py 1545953110      (an Apple Podcasts show id; this one is Huberman Lab)
import json, math, sys, urllib.request
import xml.etree.ElementTree as ET

ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"
UA = {"User-Agent": "podcast-cost-example/1.0"}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()

def seconds(text):
    """itunes:duration is seconds, MM:SS or HH:MM:SS; None when missing or unreadable."""
    try:
        parts = [float(p) for p in (text or "").strip().split(":")]
    except ValueError:
        return None
    if not parts or len(parts) > 3:
        return None
    total = 0.0
    for p in parts:
        total = total * 60 + p
    return math.ceil(total) if 1 <= total <= 86400 else None

show = json.loads(get(f"https://itunes.apple.com/lookup?id={sys.argv[1]}&entity=podcast"))["results"][0]
items = ET.fromstring(get(show["feedUrl"])).iter("item")
lengths = [s for s in (seconds(i.findtext(ITUNES + "duration")) for i in items) if s]
total = sum(lengths)
print(f"{show['collectionName']}: {len(lengths)} episodes with a duration, {total / 3600:,.1f} hours")
print(f"at $0.002 per minute: ${math.ceil(total / 60 * 0.2) / 100:,.2f}")
