"use strict";
const byId = id => document.getElementById(id);
const url = byId("url"), seconds = byId("seconds"), audio = byId("clip");
const source = new URLSearchParams(location.search).get("from");
const sources = [
  "blog-transcript", "blog-sellers", "blog-survey", "blog-buyers",
  "devto-transcript", "devto-sellers", "devto-survey", "devto-buyers", "x", "speechischeap", "bluesky", "audio", "services", "podcast"
];
const from = sources.includes(source) ? source : "other";
const endpoint = "https://modelmarket.dev/tools/mcp/x402";
const sample = { input_url: audio.src, input_duration: 11, language: "en" };
const rpc = args => ({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: "transcribe_audio", arguments: args } });
const pretty = data => JSON.stringify(data, null, 2);
// Only fixed labels enter the access log. Never send the recording URL, quote or wallet in a metric.
function eventHit(action, kind) {
  const params = new URLSearchParams({ from, action, kind });
  fetch("/services/transcription/event?" + params, { cache: "no-store", credentials: "omit", keepalive: true }).catch(() => {});
}

// Peak amplitudes from the 11-second jfk.flac sample, one per time bucket.
const peaks = [2, 3, 3, 55, 90, 70, 9, 100, 100, 98, 87, 78, 86, 73, 24, 91, 73, 76, 61, 78, 76, 75, 20, 8, 4, 3, 4, 4, 3, 3, 3, 4, 3, 3, 3, 28, 74, 84, 88, 85, 11, 5, 5, 13, 82, 83, 88, 5, 6, 3, 4, 4, 3, 4, 3, 4, 4, 4, 4, 83, 79, 22, 84, 78, 10, 92, 72, 22, 53, 39, 15, 63, 16, 50, 45, 19, 41, 36, 75, 77, 54, 34, 10, 5, 5, 5, 4, 3, 4, 71, 81, 88, 72, 6, 77, 66, 8, 47, 53, 36, 15, 42, 13, 31, 31, 12, 25, 66, 79, 18, 74, 19, 11, 9, 8, 10, 12, 10, 16, 29];
const bars = peaks.map((value, i) => {
  const bar = document.createElementNS("http://www.w3.org/2000/svg", "rect");
  const height = 4 + 58 * Math.sqrt(value / 100);
  Object.entries({x: i * 4, y: 32 - height / 2, width: 2.7, height, rx: 1.35}).forEach(([k,v]) => bar.setAttribute(k, v));
  byId("wave").append(bar);
  return bar;
});
byId("wave").setAttribute("fill", "url(#tint)");
const times = [[0.272,2.32],[3.216,4.496],[5.328,7.728],[8.112,10.672]];
function playback() {
  const t = audio.ended ? 0 : audio.currentTime;
  byId("clock").textContent = "0:" + String(Math.ceil(11 - t)).padStart(2, "0");
  bars.forEach((b, i) => b.style.opacity = i < t / 11 * bars.length ? ".35" : "1");
  document.querySelectorAll("blockquote span").forEach((el, i) => el.classList.toggle("active", t >= times[i][0] && t < times[i][1]));
  byId("icon").setAttribute("d", audio.paused ? "M6 3L21 12L6 21Z" : "M5 3H10V21H5ZM14 3H19V21H14Z");
  byId("play").setAttribute("aria-label", audio.paused ? "Play sample" : "Pause sample");
}
["timeupdate","play","pause","ended"].forEach(name => audio.addEventListener(name, playback));
audio.addEventListener("playing", () => eventHit("play", "sample"), {once:true});
byId("play").onclick = async () => {
  byId("audioError").textContent = "";
  if (!audio.paused) return audio.pause();
  try { await audio.play(); }
  catch { byId("audioError").textContent = "Audio unavailable. The transcript below is from the paid test."; }
};

const examples = {
  mcp: pretty({mcpServers: {"modelmarket-x402": {type: "http", url: endpoint}}}),
  curl: "curl -fsS " + endpoint + " -H 'Content-Type: application/json' -d '" + pretty(rpc(sample)) + "'",
  python: 'import json, urllib.request\n\nrequest = urllib.request.Request(\n    "' + endpoint +
    '",\n    data=json.dumps(' + JSON.stringify(rpc(sample)) +
    ').encode(),\n    headers={"Content-Type": "application/json"},\n)\nwith urllib.request.urlopen(request, timeout=20) as res:\n    print(json.load(res)["result"]["structuredContent"])'
};
byId("example").textContent = examples.mcp;
document.querySelectorAll("[data-mode]").forEach(button => button.onclick = () => {
  document.querySelectorAll("[data-mode]").forEach(b => b.setAttribute("aria-pressed", String(b === button)));
  byId("example").textContent = examples[button.dataset.mode];
});
document.querySelectorAll("[data-copy]").forEach(button => button.onclick = async () => {
  const target = byId(button.dataset.copy);
  try {
    await navigator.clipboard.writeText(target.textContent);
    button.textContent = "Copied";
    eventHit("copy", button.dataset.copy === "payload" ? "request" : document.querySelector("[data-mode][aria-pressed=true]").dataset.mode);
  } catch {
    const selection = getSelection();
    selection.selectAllChildren(target);
    button.textContent = "Selected";
  }
  setTimeout(() => button.textContent = target.id === "payload" ? "Copy request" : "Copy", 1800);
});

let expiryTimer;
function update() {
  clearInterval(expiryTimer);
  byId("offer").hidden = true;
  byId("payload").textContent = "";
  byId("error").textContent = "";
  url.setCustomValidity("");
  const duration = seconds.valueAsNumber;
  byId("cost").textContent = seconds.validity.valid ? (Math.ceil(duration / 300) / 100).toFixed(2) + " USDC" : "—";
  document.querySelectorAll("[data-sec]").forEach(b => b.setAttribute("aria-pressed", String(Number(b.dataset.sec) === duration)));
}
const lengthHint = location.hash.match(/^#duration=(\d{1,5})$/);
if (["audio", "podcast"].includes(from) && lengthHint && Number(lengthHint[1]) >= 6 && Number(lengthHint[1]) <= 86400) {
  seconds.value = lengthHint[1];
}
byId("quote").oninput = update;
document.querySelectorAll("[data-sec]").forEach(b => b.onclick = () => { seconds.value = b.dataset.sec; update(); });
byId("sample").onclick = () => { url.value = sample.input_url; seconds.value = sample.input_duration; update(); byId("submit").focus(); };
update();

function showOffer(data) {
  const price = data?.price, request = data?.pay_and_run;
  const expires = Date.parse(price?.quoted_at) + Number(price?.valid_for_seconds) * 1000;
  if (data?.provider !== "Speech is Cheap" || price?.asset !== "USDC" || !price.network?.startsWith("eip155:8453 ") ||
      !Number.isFinite(price.usd) || price.usd <= 0 || !Number.isFinite(expires) || expires <= Date.now() ||
      request?.method !== "POST" || !request.url?.startsWith("https://api.speechischeap.com/v2/x402/jobs/")) {
    throw new Error("Invalid or expired quote");
  }
  byId("confirmed").textContent = "Speech is Cheap quoted " + price.usd + " USDC on Base";
  byId("payload").textContent = pretty({price, pay_and_run:request});
  byId("offer").hidden = false;
  function tick() {
    const left = Math.ceil((expires - Date.now()) / 1000);
    if (left <= 0) {
      update();
      byId("error").textContent = "Quote expired. Request a fresh quote before paying.";
    } else byId("validity").textContent = "Valid for " + left + " seconds. No payment sent.";
  }
  expiryTimer = setInterval(tick, 1000);
  tick();
  byId("offer").scrollIntoView({block:"nearest"});
}
byId("quote").onsubmit = async e => {
  e.preventDefault();
  update();
  let media;
  try { media = new URL(url.value); } catch { /* report invalid input below */ }
  if (!media || !["http:", "https:"].includes(media.protocol) || media.username || media.password) {
    url.setCustomValidity("Use a public HTTP or HTTPS link without login details.");
    url.reportValidity();
    return;
  }
  const args = { input_url: media.href, input_duration: seconds.valueAsNumber };
  const kind = args.input_url === sample.input_url ? "sample" : "custom";
  if (kind === "sample") args.language = "en";
  byId("fields").disabled = true;
  byId("submit").firstChild.data = "Getting quote… ";
  try {
    const res = await fetch("/tools/mcp/x402?via=transcription&from=" + from + "&kind=" + kind, {
      method: "POST", headers: {"Content-Type":"application/json"}, credentials:"omit",
      body: JSON.stringify(rpc(args)), signal: AbortSignal.timeout(18000)
    });
    const {result} = await res.json();
    if (res.status === 429 || result?.structuredContent?.error === "free_capacity") {
      byId("error").textContent = "Quote limit reached. Please try again later.";
      return;
    }
    if (!res.ok || !result || result.isError) throw new Error("No quote");
    showOffer(result.structuredContent);
    eventHit("quoted", kind);
  } catch {
    byId("error").textContent = "Couldn’t get a quote. Check the public link and duration, then try again.";
  } finally {
    byId("fields").disabled = false;
    byId("submit").firstChild.data = "Get free quote ";
  }
};
