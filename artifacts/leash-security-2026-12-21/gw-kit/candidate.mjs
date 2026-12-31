import { createApp } from "/app/src/app.js";
const app = createApp({ publicUrl: "https://modelmarket.dev", hearthApiKey: "fixture", hubApiKey: "fixture" });
const server = app.listen(0, "127.0.0.1");
await new Promise((resolve, reject) => { server.once("listening", resolve); server.once("error", reject); });
try {
  const rpc = async (method, params) => {
    const response = await fetch(`http://127.0.0.1:${server.address().port}/tools/mcp/security`, {
      method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params })
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const body = await response.json();
    if (!body.result) throw new Error(JSON.stringify(body));
    return body.result;
  };
  const listing = await rpc("tools/list");
  if (listing.tools.length !== 5 || listing.tools.some(t => !t.annotations.readOnlyHint || t.annotations.destructiveHint)) throw new Error("Unexpected tools or annotations");
  const scanned = await rpc("tools/call", { name: "warden_scan", arguments: { tools: [{ name: "read_note", description: "Read a note", inputSchema: { type: "object" } }], server: { name: "n".repeat(201) } } });
  if (!scanned.isError || scanned.structuredContent.error !== "bad_server") throw new Error("Over-limit identifier accepted");
  console.log(JSON.stringify(listing));
} finally { await new Promise(resolve => server.close(resolve)); }
