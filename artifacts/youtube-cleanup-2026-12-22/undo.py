# Undo: set every video this cleanup made private back to the status it had before (from changes.jsonl).
import json, os
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
D = os.environ.get("HIDE_DIR", "/data/youtube-cleanup-20261222")
rows = [json.loads(l) for l in open(f"{D}/changes.jsonl")]
back = [r for r in rows if r["before"] not in ("private", "missing")]
c = Credentials.from_authorized_user_file(os.environ["YOUTUBE_TOKEN"]); c.refresh(Request())
yt = build("youtube", "v3", credentials=c, cache_discovery=False)
for r in back:
    v = yt.videos().list(part="status", id=r["id"]).execute()["items"][0]
    st = {f: v["status"][f] for f in ("embeddable", "license", "publicStatsViewable", "selfDeclaredMadeForKids",
                                       "containsSyntheticMedia") if f in v["status"]}
    st["privacyStatus"] = r["before"]
    yt.videos().update(part="status", body={"id": r["id"], "status": st}).execute()
    print("restored", r["id"], r["before"])
