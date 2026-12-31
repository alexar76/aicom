"""One whole editorial run on a COPY of the data folder, with the render and without the upload (nothing here calls
YouTube, and the copy has no channel token). Prints what was proposed, dropped and made."""
import json
import sys
from pathlib import Path

import yaml

from helios.calliope import Calliope
from helios.config import load_config
from helios.queue import QueueStore
from helios.worker import _video_luma_qc, render_script

cfg = load_config()
assert not (cfg.data_dir / "youtube").exists(), "this is not the trial copy"
muse = Calliope(cfg, QueueStore(cfg.data_dir, file_roots=[cfg.data_dir]))
print("recent:", [(e["repo"], e["images"][:1]) for e in muse.recent_episodes()])
result = muse.run_editorial_if_due(force=True)
print("result:", json.dumps({k: v for k, v in result.items() if k != "fetch"}))
last = json.loads((cfg.data_dir / "editorial" / "scout_log.jsonl").read_text().splitlines()[-1])
print("pitches:", [(p["repos"][:2], p["topic"][:70]) for p in last["pitches"]])
if not result.get("job_ids"):
    sys.exit("no episode was made")
job = next(j for j in muse.store.list_jobs() if j.id == result["job_ids"][0])
d = yaml.safe_load(Path(job.script_path).read_text())
print("title:", job.youtube["title"], "| repos", d["meta"]["repos"])
for s in d["segments"]:
    print("  ", s["visual"]["path"], "|", s["caption"], "|", s["vo"][:90])
paths = render_script(cfg, Path(job.script_path), job.vars, cfg.data_dir / "renders" / "trial")
print("video:", paths["video"], _video_luma_qc(Path(paths["video"])))
