import os
import aimarket_hub
from aimarket_hub.config import _host_list
from aimarket_hub.ui_assets import ui_asset_path
assert aimarket_hub.__version__ == "3.23.1", aimarket_hub.__version__
assert _host_list("modelmarket.dev independentai.network") == ("modelmarket.dev", "independentai.network")
home = open(ui_asset_path("terminal-home.html"), encoding="utf-8").read()
assert "function takeTurns(" in home and home.count("window.__HUB_OWN_SELLERS = [];") == 1
pages = os.path.join(os.path.dirname(aimarket_hub.__file__), "hub_routes", "pages.py")
src = open(pages).read(); compile(src, "pages.py", "exec")
assert "window.__HUB_OWN_SELLERS = {json.dumps(list(config.market_own_sellers))};" in src
print("smoke passed: 3.23.1, home", len(home), "chars")
