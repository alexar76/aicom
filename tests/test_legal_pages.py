"""modelmarket.dev/terms and /privacy: built from docs/legal, served by the apex, and HISTOR's site points to them."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_pages_are_built_from_the_current_text():
    done = subprocess.run([sys.executable, str(ROOT / "scripts/build_legal_pages.py"), "--check"], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr


def test_both_sites_have_the_addresses():
    apex = (ROOT / "deploy/nginx/modelmarket.dev.conf").read_text()
    histor = (ROOT / "histor/deploy/nginx/histor.modelmarket.dev.conf").read_text()
    assert apex.count("location ~ ^/(terms|privacy)$ {") == 1
    assert histor.count("location ~ ^/(terms|privacy)/?$ { return 301 https://modelmarket.dev/$1; }") == 1
