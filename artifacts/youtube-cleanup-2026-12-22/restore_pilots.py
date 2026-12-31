# Owner 2026-12-23: «вот эти на скрине верни», «по пилотам есть, просто сделай видимыми». Makes public again the 14
# partner-pilot videos and the three ARGUS-3 Shorts on the owner's screenshot, all hidden by hide.py on 2026-12-22.
# Runs inside the `helios` container; prints one JSON line per video (saved as restored.jsonl).
import json, os, time
from datetime import datetime, timezone
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
IDS = """pXpQTBKZuf8 7SxBa0ayLtg UN1bABcqDS0 a6CoHO5Lp6o SfTJvj5SWqw jfFCzKZwHcA Sw0sUEt_Ql8 tsP7pKP33FY Htbs47yKUnY
hxH9_UANz5Q MxKfB9e3rlo gC0351l84PA 2i9WV2YZGmM Sj9arU_VTZU 0SdghQUvllQ eUWQxYaR6QE 0Y5BqPeNXzY""".split()
c = Credentials.from_authorized_user_file(os.environ["YOUTUBE_TOKEN"]); c.refresh(Request())
yt = build("youtube", "v3", credentials=c, cache_discovery=False)
items = {v["id"]: v for v in yt.videos().list(part="snippet,status", id=",".join(IDS)).execute()["items"]}
assert len(items) == len(IDS) == 17
for i in IDS:
    v = items[i]; before = v["status"]["privacyStatus"]
    if before != "public":
        st = {f: v["status"][f] for f in ("embeddable", "license", "publicStatsViewable", "selfDeclaredMadeForKids",
                                          "containsSyntheticMedia") if f in v["status"]}
        st["privacyStatus"] = "public"
        after = yt.videos().update(part="status", body={"id": i, "status": st}).execute()["status"]["privacyStatus"]
        time.sleep(0.3)
    else:
        after = before
    print(json.dumps({"id": i, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "before": before,
                      "after": after, "title": v["snippet"]["title"]}, ensure_ascii=False), flush=True)
