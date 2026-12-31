"""Make the two old look-alike videos private once their replacements are public (owner 2026-12-26: «Переснять два
одинаковых ролика и скрыть старые?», «Да, пересними»). Private, not deleted. Runs inside helios-worker.

Not `helios unpublish`: the worker.py running on attested predates the fix of 2026-11-08 and puts a withdrawn job
back to awaiting_approval, which auto-approve publishes again. The job goes straight to `skipped` instead."""
import json
from pathlib import Path

from helios.config import file_roots, load_config
from helios.queue import QueueStore
from helios.youtube.auth import get_youtube
from helios.youtube.upload import publish_video

PAIRS = {"job_20261223_f70998b9": "job_20261226_a41d88a9", "job_20261226_ba00efac": "job_20261226_09d9496a"}
cfg = load_config()
qs = QueueStore(cfg.data_dir, file_roots=file_roots(cfg))
yt = get_youtube(client_secret=cfg.youtube_client_secret, token_path=cfg.youtube_token)
for old_id, new_id in PAIRS.items():
    old, new = qs.get_job(old_id), qs.get_job(new_id)
    items = {v["id"]: v for v in yt.videos().list(part="status,snippet", id=f"{old.video_id},{new.video_id}").execute()["items"]}
    n, o = items[new.video_id], items[old.video_id]
    assert n["status"]["privacyStatus"] == "public" and n["status"]["uploadStatus"] == "processed", (new_id, n["status"])
    assert n["snippet"]["title"] == o["snippet"]["title"], (n["snippet"]["title"], o["snippet"]["title"])
    before = o["status"]["privacyStatus"]
    publish_video(yt, old.video_id, "private")
    old.status, old.error = "skipped", f"hidden 2026-12-26, replaced by {new.video_id}"
    old.youtube["privacy"] = "private"
    qs.update_job(old)
    after = yt.videos().list(part="status", id=old.video_id).execute()["items"][0]["status"]["privacyStatus"]
    print(json.dumps({"old": old.video_id, "before": before, "after": after, "new": new.video_id, "title": n["snippet"]["title"]}))
