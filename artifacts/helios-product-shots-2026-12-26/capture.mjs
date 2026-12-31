// Capture 9:16 product screens for HELIOS with a local headless Chrome over CDP. Node 22, no packages.
//   node capture.mjs <outdir> <port> <product> [<product> ...]
// Every page is scrolled in screen-high steps; each step is saved as <product>--<page>-<step>.png with the text it
// shows in <product>--texts.json, so the screens to keep can be picked by eye and by what they say.
import { spawn } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const PAGES = {
  "alien-monitor": [["https://monitor.modelmarket.dev/?lang=en", 5, 11000, "orbit"], ["https://monitor-uni.modelmarket.dev/?lang=en", 2, 11000, "orbit"]],
  "aicom": [["https://ecosystem.modelmarket.dev/?lang=en", 9], ["https://magic-ai-factory.com/?lang=en", 2]],
  "metis": [["https://metis.modelmarket.dev/?lang=en", 3, 6000, "orbit"], ["https://alexar76.github.io/metis/?lang=en", 3, 15000, "orbit"]],
  "aimarket-hub": [["https://modelmarket.dev/?lang=en", 9], ["https://modelmarket.dev/pricing", 2], ["https://modelmarket.dev/live", 3]],
  "aimarket-mcp": [["https://modelmarket.dev/start", 2], ["https://modelmarket.dev/developers", 5]],
  "aimarket-protocol": [["https://modelmarket.dev/widget/demo?lang=en", 5]],
  "oracles": [["https://oracles.modelmarket.dev/?lang=en", 8, 7000]],
  "platon": [["https://oracles.modelmarket.dev/platon/umbral?lang=en", 5, 8000, "orbit"]],
  "dioscuri": [["https://alexar76.github.io/dioscuri/?lang=en", 8]],
  "theoros": [["https://alexar76.github.io/theoros/?lang=en", 8]],
  "helios": [["https://alexar76.github.io/helios/?lang=en", 8]],
  "acex": [["https://pulse.modelmarket.dev/?lang=en", 6, 7000]],
  "aimarket-courses": [["https://edu.modelmarket.dev/?lang=en", 8]],
  "warden": [["https://warden.modelmarket.dev/?lang=en", 9]],
  "histor": [["https://histor.modelmarket.dev/?lang=en", 7], ["https://histor.modelmarket.dev/mcp-statistics", 3]],
  "skopos": [["https://alexar76.github.io/skopos/?lang=en", 7]],
};
const [out, portArg, ...products] = process.argv.slice(2);
const port = Number(portArg);
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const chrome = spawn(CHROME, ["--headless=new", `--remote-debugging-port=${port}`,
  `--user-data-dir=${mkdtempSync(join(tmpdir(), "helios-shots-"))}`, "--no-first-run", "--hide-scrollbars", "--lang=en-US",
  "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let ws, id = 0; const pending = new Map();
for (let i = 0; i < 60 && !ws; i++) {
  try { const t = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((x) => x.type === "page"); if (t) ws = new WebSocket(t.webSocketDebuggerUrl); } catch {}
  if (!ws) await sleep(200);
}
await new Promise((r) => ws.addEventListener("open", r));
ws.addEventListener("message", (e) => { const m = JSON.parse(e.data); if (pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } });
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const js = async (expr) => (await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true })).result?.result?.value;
await send("Page.enable");
await send("Emulation.setDeviceMetricsOverride", { width: 540, height: 960, deviceScaleFactor: 2, mobile: true });
// The pages pick their language from the browser; headless Chrome takes the Mac's, which is Russian.
const ua = (await send("Browser.getVersion")).result.userAgent;
await send("Network.enable");
await send("Emulation.setUserAgentOverride", { userAgent: ua, acceptLanguage: "en-US,en" });
await send("Emulation.setLocaleOverride", { locale: "en-US" });
for (const product of products) {
  const texts = {};
  for (const [p, [url, steps, wait = 4000, mode = "scroll"]] of PAGES[product].entries()) {
    await send("Page.navigate", { url }); await sleep(wait);
    if (await js(`(()=>{const b=[...document.querySelectorAll('button,a')].find(x=>x.innerText.trim()==='EN'&&!/active|on/.test(x.className));if(b&&/[а-яё]{4}/i.test(document.body.innerText)){b.click();return true}})()`)) await sleep(2500);
    let before = -1;
    for (let s = 0; s < steps; s++) {
      if (mode === "orbit") {          // a 3D scene: turn it and come closer between screens
        if (s) {
          await send("Input.dispatchMouseEvent", { type: "mousePressed", x: 150, y: 480, button: "left", clickCount: 1 });
          for (let k = 1; k <= 12; k++) { await send("Input.dispatchMouseEvent", { type: "mouseMoved", x: 150 + k * 18, y: 480 + k * 7 * (s % 2 ? 1 : -1), button: "left", buttons: 1 }); await sleep(30); }
          await send("Input.dispatchMouseEvent", { type: "mouseReleased", x: 366, y: 480, button: "left", clickCount: 1 });
          for (let k = 0; k < 5; k++) await send("Input.dispatchMouseEvent", { type: "mouseWheel", x: 270, y: 480, deltaX: 0, deltaY: s % 3 === 2 ? 260 : -160 });
          await sleep(2500);
        }
      } else {                         // the page itself, or the tallest scrolling box when the page does not scroll
        const y = await js(`(()=>{const d=document.scrollingElement;let t=d;if(d.scrollHeight<=innerHeight+40){t=[...document.querySelectorAll('*')].filter(e=>e.scrollHeight>e.clientHeight+80&&e.clientHeight>300&&/auto|scroll/.test(getComputedStyle(e).overflowY)).sort((a,b)=>b.scrollHeight-a.scrollHeight)[0]||d}t.scrollTo({top:${s * 860},behavior:'instant'});return Math.round(t.scrollTop)})()`);
        await sleep(s ? 900 : 300);
        if (y === before) break; before = y;
      }
      const name = `${product}--${p}-${String(s).padStart(2, "0")}`;
      const r = await send("Page.captureScreenshot", { format: "png" });
      if (!r.result?.data) { console.log("no picture:", name); continue; }
      writeFileSync(join(out, `${name}.png`), Buffer.from(r.result.data, "base64"));
      texts[name] = (await js(`(()=>{const o=[];for(const e of document.querySelectorAll('h1,h2,h3,p,li,button,td,code')){const r=e.getBoundingClientRect();if(r.top>=0&&r.bottom<=innerHeight&&r.height>0)o.push(e.innerText.trim())}return o.join(' | ').replace(/\\s+/g,' ').slice(0,700)})()`)) || "";
    }
  }
  writeFileSync(join(out, `${product}--texts.json`), JSON.stringify(texts, null, 1));
  console.log(product, Object.keys(texts).length);
}
ws.close(); chrome.kill(); process.exit(0);
