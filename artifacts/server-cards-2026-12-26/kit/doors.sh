#!/bin/sh
# Print, for each MCP door of the gateway, the serverInfo and the sha256 of its tools/list result; plus /health and the x402 index hash.
B=http://127.0.0.1:9485
for p in weather symmartys emporion domains security dev x402 esim; do
  info=$(curl -s -m 15 -X POST "$B/tools/mcp/$p" -H 'content-type: application/json' -H 'accept: application/json, text/event-stream' -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"rollout-check","version":"1"}}}' | sed 's/^data: //' | python3 -c "import sys,json
for l in sys.stdin:
    l=l.strip()
    if l.startswith('{'):
        d=json.loads(l); print(json.dumps(d.get('result',{}).get('serverInfo'),sort_keys=True)); break" 2>/dev/null)
  tl=$(curl -s -m 15 -X POST "$B/tools/mcp/$p" -H 'content-type: application/json' -H 'accept: application/json, text/event-stream' -d '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' | sed 's/^data: //' | python3 -c "import sys,json,hashlib
for l in sys.stdin:
    l=l.strip()
    if l.startswith('{'):
        d=json.loads(l); t=d.get('result',{}).get('tools'); print(len(t) if t is not None else 'no-tools', hashlib.sha256(json.dumps(t,sort_keys=True,separators=(',',':')).encode()).hexdigest()); break" 2>/dev/null)
  echo "$p | tools: $tl | serverInfo: $info"
done
echo "health: $(curl -s -m 10 $B/health | cut -c1-400)"
echo "x402 index sha256: $(curl -s -m 15 $B/.well-known/x402 | sha256sum | cut -c1-64)"
