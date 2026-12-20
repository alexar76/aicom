import sys
sys.path.insert(0, "/app")
import aimarket_hub
assert aimarket_hub.__version__ == "3.23.1", aimarket_hub.__version__
import os
from aimarket_hub.config import _host_list
own = _host_list(os.environ.get("AIMARKET_MARKET_OWN_SELLERS", ""))
assert own == ("modelmarket.dev", "independentai.network", "attestedmemory.net", "magic-ai-factory.com"), own
home = open("/app/terminal-home.html", encoding="utf-8").read()
assert "function takeTurns(" in home and home.count("window.__HUB_OWN_SELLERS = [];") == 1
assert "localeCompare(String(b.source_hub_name || b.source_hub))" not in home
compile(open("/app/aimarket_hub/hub_routes/pages.py").read(), "pages.py", "exec")
assert "window.__HUB_OWN_SELLERS = {json.dumps(list(config.market_own_sellers))};" in open("/app/aimarket_hub/hub_routes/pages.py").read()
print("smoke passed: 3.23.1, own sellers", len(own), "home", len(home), "chars")
