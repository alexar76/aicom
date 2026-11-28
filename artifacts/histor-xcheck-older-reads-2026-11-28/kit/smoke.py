"""Inside the candidate image, no network, a fresh SQLite store in a temporary directory: the new store query runs,
the comparison knows when a page is full and how long a stated rate limit lasts, and the service still builds."""
import email.message, os, tempfile, urllib.error
os.environ["HISTOR_DATA_DIR"] = tempfile.mkdtemp()
os.environ.pop("HISTOR_DATABASE_URL", None)
os.environ["HISTOR_PROFILE"] = "dev"
os.environ["HISTOR_CHECKPOINT_MLDSA44"] = "0"
import histor
assert histor.__file__ == "/app/histor/__init__.py", histor.__file__
from datetime import UTC, datetime
from histor import app as app_module, digest_xcheck as dx, fingerprint_xcheck as fx
from histor.config import load_settings
from histor.service import build
services = build(load_settings())
assert services.store.history_around("0000000000000000", "2026-11-07T19:34:55Z") == []
assert app_module._timeline_runs([]) == []
application = app_module.create_app(services)
assert any(getattr(r, "path", "") == "/api/v1/servers/{target_id}" for r in application.routes)
full = [{"from": "2026-11-20T00:00:00Z", "until": "2026-11-28T00:00:00Z", "count": dx.PAGE_READS}]
moment = datetime(2026, 11, 7, tzinfo=UTC)
assert not dx.reaches(full, moment) and dx.reaches([{**full[0], "count": 3}], moment) and dx.reaches([], moment)
h = email.message.Message(); h["X-RateLimit-Remaining"] = "0"; h["X-RateLimit-Reset"] = "1000"
assert dx.rate_limit_wait(urllib.error.HTTPError("https://api.github.com/x", 403, "rate limit exceeded", h, None), now=400) == 605
assert "histor_out_of_reach" in dx.VERDICTS and fx.fetch_json.__module__ == "histor.fingerprint_xcheck"
services.close()
print("smoke ok: history_around, the full-page rule, the rate-limit wait, the app builds with the route")
