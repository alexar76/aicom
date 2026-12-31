# Make the AI-Factory channel's old videos private, keeping ten (owner 2026-12-22: «скрой старые ролики, оставить
# десяток лучших»). Private, not deleted: each change is logged with the status before, so it can be undone.
# Runs inside the `helios` container (it holds the channel token). Newest first, so the channel page clears first.
# videos.update costs 50 quota units of 10,000 a day: at most MAX per run; a quotaExceeded answer ends the run, the
# next day's timer continues. HIDE_DRY_RUN=1 only counts.
import json, os, sys, time
from datetime import datetime, timezone
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

D = os.environ.get("HIDE_DIR", "/data/youtube-cleanup-20261222")
MAX = int(os.environ.get("HIDE_MAX", "180"))
plan = json.load(open(f"{D}/plan.json"))
keep = set(plan["keep"])
log_path = f"{D}/changes.jsonl"
done = set()
if os.path.exists(log_path):
    for line in open(log_path):
        r = json.loads(line)
        if r.get("after") == "private":
            done.add(r["id"])
todo = [i for i in reversed(plan["hide"]) if i not in keep and i not in done]  # plan["hide"] is oldest first
print("left to hide:", len(todo), "| already hidden by this script:", len(done))
if os.environ.get("HIDE_DRY_RUN") == "1" or not todo:
    sys.exit(0)
c = Credentials.from_authorized_user_file(os.environ["YOUTUBE_TOKEN"]); c.refresh(Request())
yt = build("youtube", "v3", credentials=c, cache_discovery=False)
UPDATABLE = ("embeddable", "license", "privacyStatus", "publicStatsViewable", "publishAt",
             "selfDeclaredMadeForKids", "containsSyntheticMedia")
changed = 0
with open(log_path, "a") as log:
    for k in range(0, len(todo), 50):
        batch = todo[k:k + 50]
        items = {v["id"]: v for v in yt.videos().list(part="status", id=",".join(batch)).execute().get("items", [])}
        for vid in batch:
            if changed >= MAX:
                break
            v = items.get(vid)
            if not v:
                log.write(json.dumps({"id": vid, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                      "before": "missing", "after": "missing"}) + "\n"); continue
            before = v["status"]["privacyStatus"]
            if before == "private":
                log.write(json.dumps({"id": vid, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                      "before": before, "after": "private"}) + "\n"); continue
            status = {f: v["status"][f] for f in UPDATABLE if f in v["status"]}
            status["privacyStatus"] = "private"
            try:
                yt.videos().update(part="status", body={"id": vid, "status": status}).execute()
            except HttpError as e:
                if "quota" in str(e).lower():
                    print("quota reached after", changed, "changes"); log.flush(); sys.exit(0)
                print("error", vid, e); continue
            log.write(json.dumps({"id": vid, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                  "before": before, "after": "private"}) + "\n"); log.flush()
            changed += 1
            time.sleep(0.3)
        if changed >= MAX:
            break
print("hidden this run:", changed, "| left:", len(todo) - changed)
