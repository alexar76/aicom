// Capture ARGUS screens for HELIOS (9:16) with a local headless Chrome over CDP. Node 22, no packages.
//   node capture.mjs <outdir>
import { spawn } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const out = process.argv[2];
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const port = 9333;
const profile = mkdtempSync(join(tmpdir(), "argus-shots-"));
const chrome = spawn(CHROME, ["--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`,
  "--no-first-run", "--hide-scrollbars", "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let ws, id = 0; const pending = new Map();
for (let i = 0; i < 50; i++) { try { const r = await fetch(`http://127.0.0.1:${port}/json`); const tabs = await r.json();
  const t = tabs.find((x) => x.type === "page"); if (t) { ws = new WebSocket(t.webSocketDebuggerUrl); break; } } catch {} await sleep(200); }
await new Promise((r) => ws.addEventListener("open", r));
ws.addEventListener("message", (e) => { const m = JSON.parse(e.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } });
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const js = async (expr) => (await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true })).result?.result?.value;
await send("Emulation.setDeviceMetricsOverride", { width: 540, height: 960, deviceScaleFactor: 2, mobile: true });
async function go(url) { await send("Page.navigate", { url }); await sleep(4000); }
async function shot(name) { const r = await send("Page.captureScreenshot", { format: "png" }); writeFileSync(join(out, name), Buffer.from(r.result.data, "base64")); console.log("saved", name); }
await send("Page.enable");
await go("https://magic-ai-factory.com/argus/?lang=en"); await shot("argus-shot-01.png");
// The comparison table ("ARGUS vs. that other agent"), not the feature grid with its wallet and lottery cards.
await js(`[...document.querySelectorAll('h2,h3')].find(h=>/other agent/i.test(h.innerText)).scrollIntoView({block:'start'})`); await sleep(1200); await shot("argus-shot-02.png");
await js(`document.querySelector('#install').scrollIntoView({block:'start'})`); await sleep(1200); await shot("argus-shot-03.png");
await go("https://magic-ai-factory.com/argus/chat/?lang=en"); await shot("argus-shot-04.png");
await js(`(()=>{const b=[...document.querySelectorAll('button')].find(x=>/How WARDEN checks tools/.test(x.innerText)); b.click();})()`);
await sleep(800); await shot("argus-shot-05.png");
await js(`document.querySelector('form button[type=submit]').click()`);
let last = 0;
for (let i = 0; i < 60; i++) { await sleep(2000); const n = await js(`document.querySelector('main')?.innerText.length||0`);
  if (i > 5 && n === last) break; last = n; }
await shot("argus-shot-06.png");
console.log("chat text:", (await js(`document.querySelector('main')?.innerText.slice(0,900)`)) || "");
// The ARGUS cartoon ("WARDEN blocks sketchy tools"): its four scenes, one per click on Skip.
await go("https://magic-ai-factory.com/argus/humor-cartoon.html");
for (let s = 1; s <= 4; s++) {
  await shot(`cartoon-${s}.png`);
  console.log("scene", s, ((await js(`document.body.innerText`)) || "").replace(/\s+/g, " ").slice(0, 160));
  await js(`[...document.querySelectorAll('button')].find(b=>/Skip/.test(b.innerText))?.click()`); await sleep(2500);
}
ws.close(); chrome.kill();
