"""patch_home.py NEW_MAIN_HOME RUNNING_HOME OUT — put main's catalogue order (sortCaps and its helpers) and the
own-sellers line into a hub's own home page, leaving the rest of that page as it is."""
import sys
main = open(sys.argv[1], encoding="utf-8").read()
page = open(sys.argv[2], encoding="utf-8").read()
OLD = ("  function sortCaps(list) {\n    list.sort((a, b) =>\n      String(a.source_hub_name || a.source_hub).localeCompare(String(b.source_hub_name || b.source_hub))\n"
       "      || String(a.capability_id).localeCompare(String(b.capability_id))\n    );\n    return list;\n  }")
a = main.index("  // The catalogue's order (owner, 2026-12-19)."); b = main.index("  async function fetchCapsPage(", a)
NEW = main[a:b].rstrip("\n")
BRAND = '  window.__HUB_BRAND = "modelmarket.dev";\n'
i = main.index(BRAND); j = main.index("window.__HUB_OWN_SELLERS = [];\n", i) + len("window.__HUB_OWN_SELLERS = [];\n")
BRAND_NEW = main[i:j]
assert page.count(OLD) == 1 and page.count(BRAND) == 1, "the page is not the shape the patch was made for"
out = page.replace(OLD, NEW).replace(BRAND, BRAND_NEW)
open(sys.argv[3], "w", encoding="utf-8").write(out)
