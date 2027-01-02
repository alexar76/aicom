// From aicom: node okx-a2mcp/scripts/check-guides.mjs
// Local gateway, real site CSS, stubbed upstreams. No external calls.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import { createApp } from "../src/app.js";
import { pathFor } from "../src/web/pages.js";

const hub = new URL("../../aimarket-hub/", import.meta.url);
const css = execFileSync("python3", ["-c", "from aimarket_hub.theme import SITE_CSS; print(SITE_CSS)"], { cwd: fileURLToPath(hub) });
const calls = [];
const app = createApp({ webPerMinute: 120, publicUrl: "https://modelmarket.dev", hubApiKey: "test", hearthApiKey: "test",
  fetchImpl: async (url, init) => {
    const input = JSON.parse(init.body);
    calls.push(input);
    let response = { success: true, result: { checked: input.input }, receipt: { sig: "fixture" } };
    if (url.endsWith("/api/v1/check")) response = { match: "not-listed" };
    if (url.endsWith("/changes-by-date")) response = {
      filter: input.tool ? { tool: input.tool, field: input.field } : undefined,
      type: "histor.changes-by-date/v1", verdict: input.package ? "unknown" : "changed",
      coverage: input.package ? "none" : "partial", reasons: input.package ? ["target-not-listed"] : ["observation-gap"],
      window: { since: input.since, until: input.until }, toolCounts: [{ count: 8 }, { count: 11 }, { count: 7 }],
      changes: input.package ? [] : [
        { observedAt: input.since, added: ["<script>"], removed: [], modified: input.tool ? [
          { tool: input.tool, fields: ["inputSchema"], schemaChanges: { inputSchema: [
            { path: '$."required"[0]', op: "changed", old: "number", new: "company_number" },
            { path: '$."<script>"', op: "removed" }
          ] } }
        ] : [], url: "https://histor.modelmarket.dev/log/api/v1/changes/246582" },
        { observedAt: input.until, added: [], removed: ["<script>"], modified: [], url: "javascript:alert(1)" }
      ]
    };
    return Response.json(response);
  } });
const browser = await chromium.launch();
const server = await new Promise(resolve => {
  const instance = app.listen(0, "127.0.0.1", () => resolve(instance));
});
const base = "http://127.0.0.1:" + server.address().port;
try {
  for (const width of [375, 1280]) {
    const page = await browser.newPage({ viewport: { width, height: 812 }, permissions: ["clipboard-read", "clipboard-write"],
      userAgent: "Mozilla/5.0 (local Chromium)" });
    const errors = [];
    page.setDefaultTimeout(6000);
    page.on("pageerror", e => errors.push(e.message));
    page.on("response", r => { if (r.status() >= 400) console.warn(r.url(), r.status()); });
    await page.route("**/*", route => {
      const url = new URL(route.request().url());
      if (url.origin !== base) return route.abort();
      if (url.pathname.endsWith(".svg")) return route.fulfill({ contentType: "image/svg+xml", body: '<svg xmlns="http://www.w3.org/2000/svg"/>' });
      if (url.pathname === "/assets/site.css") return route.fulfill({ contentType: "text/css", body: css });
      if (/^\/assets\/fonts\/[\w.-]+$/.test(url.pathname)) {
        const path = new URL("aimarket_hub" + url.pathname, hub);
        return route.fulfill({ body: readFileSync(path), contentType: url.pathname.endsWith(".css") ? "text/css" : "font/woff2" });
      }
      return route.continue();
    });
    const fits = async () => assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), page.url());
    for (const [referer, id, label] of [
      ["https://latlas.dev/en/mcp/dev.modelmarket/coding-agents", "dev", "atlas"],
      ["https://contextdog.com/s/dev.modelmarket/x402-jobs", "x402", "contextdog"],
      ["https://www.stork.ai/mcp/dev-modelmarket-mcp-security", "security", "stork"],
      ["https://contextdog.com/s/dev.modelmarket/weather", "weather", "contextdog"],
      ["https://latlas.dev/en/mcp/dev.modelmarket/emporion?secret=ignored", "symmartys", "atlas-emporion"],
    ]) {
      await page.goto(base + "/tools/", { referer });
      const group = page.locator(".quick-guide.preferred");
      assert.equal(await group.getAttribute("data-profile"), id);
      assert.equal(await group.locator("a").getAttribute("href").then(url => new URL(url, base).search), "?from=" + label);
      await group.locator("button").click();
      await group.locator(".done").waitFor();
      const saved = JSON.parse(await page.evaluate(() => navigator.clipboard.readText()));
      assert.equal(saved.mcpServers["modelmarket-" + id].url, "https://modelmarket.dev/tools/mcp/" + id);
      await fits();
    }
    await page.goto(base + "/tools/", { referer: "https://latlas.dev.evil.invalid/en/mcp/dev.modelmarket/weather" });
    assert.equal(await page.locator(".preferred").count(), 0);
    const before = calls.length;
    await page.goto(base + "/tools/");
    await page.locator('a[href="/tools/mcp?from=tools#symmartys"]').click();
    await page.waitForURL("**/mcp?from=tools#symmartys");
    assert.equal(calls.length, before);
    for (const id of ["symmartys", "weather", "domains", "security", "dev", "x402"]) {
      await page.goto(base + "/tools/mcp?from=registry#" + id, { referer: "https://latlas.dev/" });
      const card = page.locator("#" + id);
      if (id === "x402") assert.equal(await card.locator("[data-demo]").count(), 0);
      else await card.locator("[data-demo]").waitFor();
      await page.waitForFunction(id => {
        const top = document.getElementById(id).getBoundingClientRect().top;
        return top >= 60 && top < 145;
      }, id);
      await fits();
      if (process.env.SHOTS && id === "symmartys") await page.screenshot({ path: process.env.SHOTS + "/guide" + width + ".png" });
      for (const kind of ["url", "config", "vscode", "example"]) {
        const pre = card.locator('[data-copy-kind="' + kind + '"]');
        if (kind !== "url") await pre.locator("xpath=ancestor::details/summary").click();
        const btn = pre.locator("../button");
        await btn.click();
        await btn.locator("xpath=self::*[contains(@class,'done')]").waitFor();
        const copied = await page.evaluate(() => navigator.clipboard.readText());
        const url = "https://modelmarket.dev/tools/mcp/" + id;
        if (kind === "url") assert.equal(copied, url);
        else if (kind === "example") assert.equal(JSON.parse(copied).method, "tools/call");
        else assert.equal(JSON.parse(copied)[kind === "config" ? "mcpServers" : "servers"]["modelmarket-" + id].url, url);
        await fits();
      }
      if (id === "symmartys") {
        await card.locator("[data-demo]").click();
        await card.locator("output").getByText(/NL004495445B01/).waitFor();
        assert.equal(calls.at(-1).input.vat, "NL004495445B01");
      }
    }
    const counters = (await (await fetch(base + "/tools/mcp/_counters")).json()).counters;
    for (const action of ["open", "copy-url", "copy-config", "copy-vscode", "sample-ok"]) assert.ok(counters["symmartys:guide:atlas:" + action], action);
    for (const lang of ["en", "ru", "es", "fr", "zh"]) {
      await page.goto(base + pathFor(lang, "histor-check") + "?from=blog-description-edits");
      assert.ok((await page.locator(".lang-menu a").first().getAttribute("href")).includes("?from=blog-description-edits"));
      const sample = page.waitForRequest(r => r.url().endsWith("/tools/api/histor-check"));
      await page.click("#date-example");
      await sample;
      await page.locator("#result .diff").first().waitFor();
      assert.equal(await page.locator("#result script").count(), 0);
      assert.equal(await page.locator("#result a").count(), 1);
      assert.match(await page.locator("#result .kv").innerText(), /8 → 11 → 7/);
      await fits();
      if (process.env.SHOTS && lang === "ru") await page.screenshot({ path: process.env.SHOTS + "/dates" + width + ".png" });
      await page.fill("#f-tool", "company_lookup");
      await page.selectOption("#f-field", "inputSchema");
      await page.click("#run");
      await page.getByText(/number → company_number/).first().waitFor();
      assert.equal(await page.locator("#result script").count(), 0);
      assert.equal(calls.at(-1).tool, "company_lookup");
      await fits();
      await page.fill("#f-query", "npm:@playwright/mcp");
      const custom = page.waitForRequest(r => r.url().endsWith("/tools/api/histor-check?from=blog-description-edits"));
      await page.click("#run");
      assert.equal((await custom).postDataJSON().package, "npm:@playwright/mcp");
      await page.waitForFunction(() => !document.getElementById("run").disabled);
      assert.match(await page.locator("#result").innerText(), /target-not-listed/, lang + " " + await page.locator("#result").innerText());
      await page.click("#example");
      await page.waitForFunction(() => !document.getElementById("run").disabled);
      assert.equal(await page.inputValue("#f-since"), "");
      assert.equal(await page.inputValue("#f-until"), "");
      await page.fill("#f-until", "2026-12-01");
      await page.click("#run");
      await page.locator("#result .callout-bad").waitFor();
    }
    const counts = (await (await fetch(base + "/tools/mcp/_counters")).json()).counters;
    assert.ok(counts["histor:web:dates:sample:changed:partial"]);
    assert.ok(counts["histor:web:dates:custom:unknown:none"]);
    await page.goto(base + "/tools/", { referer: "https://latlas.dev/" });
    assert.equal(await page.locator('.mcp-links a[href$="#symmartys"]').getAttribute("href"), base + "/tools/mcp?from=atlas#symmartys");
    assert.deepEqual(errors, []);
    console.log("PASS", width, "MCP connections, clipboard, sample, counters and HISTOR in five languages");
    await page.close();
  }
} finally {
  await browser.close();
  server.close();
}
