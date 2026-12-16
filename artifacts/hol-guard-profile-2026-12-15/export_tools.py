import asyncio, json, sys
from aimarket_oracle_gateway.stdio_server import mcp
async def main():
    tools = await mcp.list_tools()
    out = []
    for t in tools:
        d = t.model_dump(mode="json", by_alias=True, exclude_none=True)
        out.append(d)
    json.dump({"tools": out}, sys.stdout, indent=2, sort_keys=True, ensure_ascii=False)
asyncio.run(main())
