"""Render the newest script of the trial copy once more (no language model, no upload)."""
import sys
from pathlib import Path

from helios.config import load_config
from helios.worker import render_script

cfg = load_config()
assert not (cfg.data_dir / "youtube").exists(), "this is not the trial copy"
script = max((cfg.data_dir / "scripts").glob("calliope_*.yaml"), key=lambda p: p.stat().st_mtime)
print("script:", script.name, "video:", render_script(cfg, script, {}, cfg.data_dir / "renders" / "again")["video"])
sys.exit(0)
