# Delete the four old ARGUS-3 videos (owner 2026-12-17: «Да, удали все 4 старых видео ARGUS»), after checking that
# each has its re-rendered replacement public. DELETE_DRY_RUN=1 only checks.
import os
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
PAIRS = {"2w8OBgg_Ono": "WBbAv6LNLc0", "bHt7OnFvc10": "0Y5BqPeNXzY", "nKTQ-bcgyzs": "eUWQxYaR6QE", "tCnLaUCHfgw": "0SdghQUvllQ"}
c = Credentials.from_authorized_user_file(os.environ["YOUTUBE_TOKEN"]); c.refresh(Request())
print("scopes:", c.scopes)
yt = build("youtube", "v3", credentials=c, cache_discovery=False)
items = {i["id"]: i for i in yt.videos().list(part="status,snippet,processingDetails", id=",".join(list(PAIRS) + list(PAIRS.values()))).execute()["items"]}
for old, new in PAIRS.items():
    o, n = items.get(old), items.get(new)
    ok = bool(o and n and n["status"]["privacyStatus"] == "public" and n["status"]["uploadStatus"] == "processed"
              and n["snippet"]["title"] == o["snippet"]["title"])
    print(old, "->", new, "| new public+processed, same title:", ok, "|", (o or {}).get("snippet", {}).get("title", "MISSING")[:60])
    if not ok:
        print("   STOP: replacement not ready; not deleting", old); continue
    if os.environ.get("DELETE_DRY_RUN") == "1":
        continue
    yt.videos().delete(id=old).execute()
    print("   DELETED", old)
left = yt.videos().list(part="id", id=",".join(PAIRS)).execute().get("items", [])
print("old ids still listed:", [i["id"] for i in left])
