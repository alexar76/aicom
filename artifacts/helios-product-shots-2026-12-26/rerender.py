"""Queue the episodes of 2026-12-23 and 12-26 again with their products' own screens (owner 2026-12-26: «Да,
пересними»). Runs inside helios-worker; the worker uploads and, with HELIOS_AUTO_APPROVE=1, publishes them.

In "The Map Legend" the Pulse Terminal's address becomes pulse.modelmarket.dev, in the voice and in the description:
the old one, magic-ai-factory.com/pulse, opened a blank page. The Pulse line shows the Pulse screen."""
import json
from pathlib import Path

import yaml

from helios.config import file_roots, load_config
from helios.queue import QueueStore
from helios.visuals_catalog import product_shots

cfg = load_config()
qs = QueueStore(cfg.data_dir, file_roots=file_roots(cfg))
for jid in ("job_20261223_f70998b9", "job_20261226_ba00efac"):
    old = qs.get_job(jid)
    src = Path(old.script_path)
    text = src.read_text(encoding="utf-8")
    yt = json.loads(json.dumps(old.youtube))
    if jid.endswith("ba00efac"):
        assert "magic-ai-factory.com/pulse" in text and "https://magic-ai-factory.com/pulse/" in yt["description"]
        text = text.replace("https://magic-ai-factory.com/pulse/", "https://pulse.modelmarket.dev/")
        text = text.replace("magic-ai-factory.com/pulse", "pulse.modelmarket.dev")
        yt["description"] = yt["description"].replace("https://magic-ai-factory.com/pulse/", "https://pulse.modelmarket.dev/")
    data = yaml.safe_load(text)
    shots = product_shots(data["meta"]["repos"][0], cfg.asset_roots)
    assert len(shots) >= len(data["segments"]), shots
    for seg, name in zip(data["segments"], shots):
        if "PULSE" in seg["caption"]:
            name = "acex-shot-01.jpg"
        seg["visual"] = {"type": "image", "path": name, "kenburns": True}
    assert "ai-factory.com/pulse" not in json.dumps([data, yt])
    key = old.idempotency_key + ":screens-20261226"
    if any(j.idempotency_key == key for j in qs.list_jobs()):
        print(jid, "already queued")
        continue
    new = src.with_name(src.stem + "-screens.yaml")
    new.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    yt["privacy"] = "private"
    job = qs.enqueue(template=old.template, vars=dict(old.vars), youtube=yt, idempotency_key=key,
                     source="calliope-rerender", script_path=str(new), phase=old.phase)
    print(jid, old.video_id, "->", job.id, [s["visual"]["path"] for s in data["segments"]])
