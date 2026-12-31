# Owner 2026-12-23: «только шортсы, полные не надо возвращать, которые я на скрине дал», «там их 7». restore_pilots.py had
# also opened ten horizontal pilot videos; this makes those ten private again. The seven Shorts stay public.
# Runs inside the `helios` container; prints one JSON line per video (saved as rehidden.jsonl).
import json, os, time
from datetime import datetime, timezone
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
FULL = """pXpQTBKZuf8 7SxBa0ayLtg UN1bABcqDS0 a6CoHO5Lp6o SfTJvj5SWqw Sw0sUEt_Ql8 tsP7pKP33FY Htbs47yKUnY
MxKfB9e3rlo 2i9WV2YZGmM""".split()
SHORTS = "jfFCzKZwHcA hxH9_UANz5Q gC0351l84PA Sj9arU_VTZU 0SdghQUvllQ eUWQxYaR6QE 0Y5BqPeNXzY".split()
assert len(FULL) == 10 and len(SHORTS) == 7 and not set(FULL) & set(SHORTS)
c = Credentials.from_authorized_user_file(os.environ["YOUTUBE_TOKEN"]); c.refresh(Request())
yt = build("youtube", "v3", credentials=c, cache_discovery=False)
items = {v["id"]: v for v in yt.videos().list(part="snippet,status", id=",".join(FULL)).execute()["items"]}
for i in FULL:
    v = items[i]; before = v["status"]["privacyStatus"]
    st = {f: v["status"][f] for f in ("embeddable", "license", "publicStatsViewable", "selfDeclaredMadeForKids",
                                      "containsSyntheticMedia") if f in v["status"]}
    st["privacyStatus"] = "private"
    after = yt.videos().update(part="status", body={"id": i, "status": st}).execute()["status"]["privacyStatus"]
    print(json.dumps({"id": i, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "before": before,
                      "after": after, "title": v["snippet"]["title"]}, ensure_ascii=False), flush=True)
    time.sleep(0.3)
