# Re-render the four ARGUS-3 episodes of 2026-12-08..17 with one ARGUS screen per segment (owner 2026-12-17:
# «4 видео последних пересними»). Runs inside helios-worker. New script copies, new private jobs; the old jobs and
# videos are left as they are (deleting the old videos is a separate step). RERENDER_DRY_RUN=1 enqueues nothing.
import os
from pathlib import Path

import yaml

from helios.config import file_roots, load_config
from helios.queue import QueueStore
from helios.visuals_catalog import product_shots

JOBS = ["job_20261208_7746ac2e", "job_20261211_a0666729", "job_20261214_ad315e97", "job_20261217_cb9cb5d0"]
cfg = load_config()
qs = QueueStore(Path("/data"), file_roots=file_roots(cfg))
shots = product_shots("argus", cfg.asset_roots)
assert len(shots) >= 2, shots
dry = os.environ.get("RERENDER_DRY_RUN") == "1"
for k, jid in enumerate(JOBS):
    old = qs.get_job(jid)
    src = Path(old.script_path)
    data = yaml.safe_load(src.read_text(encoding="utf-8"))
    for i, seg in enumerate(data["segments"]):
        name = shots[(i + k) % len(shots)]  # each episode starts on a different screen
        seg["visual"] = {"type": "image", "path": name, "kenburns": True}
    new = src.with_name(src.stem + "-shots.yaml")
    ikey = old.idempotency_key + ":shots-20261217"
    live = [j.id for j in qs.list_jobs() if j.idempotency_key == ikey]
    print(jid, "->", new.name, [s["visual"]["path"] for s in data["segments"]], "| title:", old.youtube.get("title"))
    if live:
        print("   SKIP: already queued", live)
        continue
    if dry:
        continue
    new.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    yt = dict(old.youtube)
    yt["privacy"] = "private"
    job = qs.enqueue(template=old.template, vars=dict(old.vars), youtube=yt, idempotency_key=ikey,
                     source="calliope-rerender", script_path=str(new), phase=old.phase)
    print("   ENQUEUED", job.id, job.status)
