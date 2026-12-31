"""modelmarket.dev/.well-known/security.txt (RFC 9116): required fields, one address, and a date still ahead.

The file says when it expires, and an expired one tells a finder not to use it. This fails a month early, so the
date is moved while the file is still valid.
"""

import datetime as dt
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "deploy" / "nginx"
FILE = ROOT / "static" / "modelmarket-root" / "security.txt"


def _fields() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for line in FILE.read_text().splitlines():
        if line and not line.startswith("#"):
            name, value = line.split(": ", 1)
            out.setdefault(name, []).append(value)
    return out


def test_required_fields_and_expiry():
    fields = _fields()
    assert fields["Contact"] and all(c.startswith(("mailto:", "https://")) for c in fields["Contact"])
    assert fields["Canonical"] == ["https://modelmarket.dev/.well-known/security.txt"]
    assert len(fields["Expires"]) == 1
    left = dt.datetime.fromisoformat(fields["Expires"][0].replace("Z", "+00:00")) - dt.datetime.now(dt.timezone.utc)
    assert left > dt.timedelta(days=30), "move Expires in security.txt and install it on factory-vps"
    assert left < dt.timedelta(days=366), "RFC 9116 advises less than a year"


def test_the_site_file_serves_it_and_the_patch_runs_once():
    spec = importlib.util.spec_from_file_location("apex_root_files", ROOT / "apex_root_files.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    conf = (ROOT / "modelmarket.dev.conf").read_text()
    assert conf.count("location = /.well-known/security.txt {") == 1
    assert mod.patch(conf) == (conf, [])
