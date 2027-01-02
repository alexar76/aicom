// Run against an unpacked, trusted release with its dependencies installed.
// No credentials, config, network providers or tools are needed. The child
// receives a temporary HOME and a minimal environment, never a user's API keys.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { createInterface } from "node:readline";
import { once } from "node:events";

const modes = new Map([
  ["@alexar76/argus3", { bin: "argus", args: ["mcp"], scope: "Agent-internal operations are not MCP tools." }],
  ["@aimarket/warden", { bin: "warden-mcp", args: [], scope: "Default stdio server. Task mode and wrapped servers have separate menus." }],
]);
const [dir, action, file] = process.argv.slice(2);
if (!file || !["--write", "--check"].includes(action)) throw Error("PACKAGE_ROOT --write|--check FILE.json");
const read = path => JSON.parse(readFileSync(path, "utf8"));
const pkg = read(join(dir, "package.json"));
const mode = modes.get(pkg.name);
assert(mode, "unknown package");
const home = mkdtempSync(join(tmpdir(), "mcp-release-"));
// Pin a blank config so development checkouts cannot discover package-local servers.
writeFileSync(join(home, "argus.config.json"), "{}");
const child = spawn(process.execPath, [resolve(dir, pkg.bin[mode.bin]), ...mode.args], {
  env: { HOME: home, PATH: process.env.PATH }, cwd: home, stdio: ["pipe", "pipe", "inherit"],
});
const closed = once(child, "close");
const timer = setTimeout(() => child.kill("SIGKILL"), 20000);
const lines = createInterface({ input: child.stdout })[Symbol.asyncIterator]();
function send(method, params, id) {
  child.stdin.write(JSON.stringify({ jsonrpc: "2.0", method, params, id }) + "\n");
}
async function request(method, params, id) {
  send(method, params, id);
  const { value, done } = await lines.next();
  assert(!done, "MCP server exited before replying");
  const reply = JSON.parse(value);
  assert.equal(reply.jsonrpc, "2.0");
  assert.equal(reply.id, id);
  assert(!reply.error && reply.result, method + " failed");
  return reply.result;
}

try {
  const init = await request("initialize", {
    protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "release-menu", version: "1" },
  }, 1);
  assert.equal(init.serverInfo.version, pkg.version);
  send("notifications/initialized", {});
  const result = await request("tools/list", {}, 2);
  assert(!result.nextCursor, "incomplete menu, check pagination before publishing");
  assert(result.tools.length > 0);
  const tools = result.tools.map(({ name, inputSchema }) => {
    assert.match(name, /^[a-z][a-z0-9_]+$/);
    assert.equal(inputSchema.type, "object");
    return name;
  }).sort();
  assert.equal(new Set(tools).size, tools.length);
  const menu = {
    package: pkg.name, version: pkg.version, transport: "stdio", command: mode.bin, args: mode.args,
    protocolVersion: init.protocolVersion, method: "tools/list", scope: mode.scope,
    toolCount: tools.length, tools,
    entrypointSha256: createHash("sha256").update(readFileSync(join(dir, pkg.bin[mode.bin]))).digest("hex"),
  };
  if (action === "--write") writeFileSync(file, JSON.stringify(menu, null, 2) + "\n", { flag: "wx" });
  else assert.deepEqual(menu, read(file), "release differs from the checked-in MCP menu");
  console.log(pkg.name, pkg.version, tools.length, "tools", action);
} finally {
  child.stdin.end();
  if (child.exitCode === null) child.kill();
  await closed;
  clearTimeout(timer);
  rmSync(home, { recursive: true, force: true });
}
