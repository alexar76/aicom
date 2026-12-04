"""Run inside the candidate image (from /app, no network): build the app on a scratch data dir and check the
catalogue it serves: every agent's source file is served and matches its handler_sha256, package-check is listed."""
import hashlib
import json
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from hestia.app import build_app
from hestia.config import Settings

c = TestClient(build_app(Settings.for_test(Path(tempfile.mkdtemp()))))
catalog = c.get("/agents/catalog.json").json()
bad = [a["slug"] for a in catalog["agents"]
       if hashlib.sha256(c.get("/agents/" + a["source_file"]).content).hexdigest() != a["handler_sha256"]]
out = {"agents": len(catalog["agents"]), "bad": bad,
       "package_check": any(a["slug"] == "package-check" for a in catalog["agents"]),
       "warden_042": "@aimarket/warden 0.42.0 " in c.get("/agents/src/warden-scan.js").text,
       "pages": [c.get(f"/agents/index{lang}.html").status_code for lang in ("", ".ru", ".es", ".fr", ".zh")],
       "in_page": "package.check@v1" in c.get("/agents/").text,
       "escape": c.get("/agents/..%2f..%2fhestia%2fapp.py").status_code,
       "health": c.get("/health").json().get("ok")}
print(json.dumps(out))
assert out["agents"] == 32 and not bad and out["package_check"] and out["warden_042"] and out["in_page"] and out["pages"] == [200] * 5
assert out["escape"] in (400, 404) and out["health"] is True
print("CANDIDATE-OK")
