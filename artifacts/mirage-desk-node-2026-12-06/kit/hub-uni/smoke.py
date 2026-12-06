"""Run inside the new image, no network, from /app the way the hub runs:
    docker run --rm --network none -w /app -v smoke.py:/tmp/smoke.py:ro --tmpfs /app/data --entrypoint python3 IMAGE \
        -c "exec(compile(open('/tmp/smoke.py').read(), '/tmp/smoke.py', 'exec'))"
"""
import json
from aimarket_hub import federation_assay, crawler  # noqa: F401  (both must import with the new module)
from aimarket_hub.ui_assets import ui_asset_path
assert federation_assay.__file__.startswith("/app/"), federation_assay.__file__
out = federation_assay.fetch_failed_detail(
    Exception("Client error '404 Not Found' for url 'https://198.44.107.77/.well-known/ai-market.json'\n"
              "For more information check: https://developer.mozilla.org/x"), "https://mirage.fyi/.well-known/ai-market.json")
assert out == "fetch failed: Client error '404 Not Found' for url 'https://mirage.fyi/.well-known/ai-market.json'", out
html = open(ui_asset_path("terminal-home.html")).read()
assert "function notHubHint(" in html and "${notHubHint(blockers)}" in html
ui = json.load(open(ui_asset_path("hub-ui-i18n.json")))["ui"]
assert all(ui[l].get("why_not_a_hub") and ui[l].get("why_not_a_hub_link") for l in ("en", "ru", "es", "fr", "zh"))
print("smoke ok")
