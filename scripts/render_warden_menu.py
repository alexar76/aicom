"""Link a released WARDEN landing to its checked stdio menu without changing the npm candidate."""
import json
import re
import sys
from pathlib import Path


def render(page: str, menu: dict) -> str:
    version = menu["version"]
    if (menu["package"] != "@aimarket/warden" or not re.fullmatch(r"\d+\.\d+\.\d+", version)
            or menu["method"] != "tools/list" or menu["args"] != [] or menu["transport"] != "stdio"
            or menu["toolCount"] != len(set(menu["tools"])) or not menu["tools"]):
        raise ValueError("Invalid default WARDEN menu")
    versions = set(re.findall(r"@aimarket/warden@(\d+\.\d+\.\d+)", page))
    if versions != {version}:
        raise ValueError(f"Landing pins {versions}, menu is {version}")
    marker = '<div class="badges">'
    if page.count(marker) != 1 or "/tools/mcp/menus/warden-" in page:
        raise ValueError("Expected one unmodified WARDEN badge row")
    href = f"https://modelmarket.dev/tools/mcp/menus/warden-{version}.json"
    link = f'<a class="badge" href="{href}">MCP {version} · tools/list ({menu["toolCount"]}) · JSON</a>'
    return page.replace(marker, marker + "\n      " + link)


if __name__ == "__main__":
    source, menu, output = map(Path, sys.argv[1:])
    output.write_text(render(source.read_text(), json.loads(menu.read_bytes())))
