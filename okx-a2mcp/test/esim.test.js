import { test } from "node:test";
import assert from "node:assert/strict";
import { countrySlug, esimPrices } from "../src/esim.js";

const FILE = {
  checked: "2026-12-19 18:59 UTC",
  plans: [
    { gb: 1, days: 7, tutu: { cents: 189, url: "https://tutuesim.com/en/esim/japan/?src=aimarket&plan=JC063" },
      atli: { cents: 499, url: "https://app.heyatli.com/explore/jp/59dff4c7-c8fa-4a2e-a393-54cfb5ba8063?referral=MODELMARKET" } },
    { gb: 20, days: 30, atli: { cents: 2499, url: "https://app.heyatli.com/explore/jp/00000000-0000-0000-0000-000000000000?referral=MODELMARKET" } },
  ],
  networks: ["NTT Docomo", "SoftBank"],
};
const answer = (status, body) => async (url) => {
  answer.last = url;
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
};
const at = (iso) => () => Date.parse(iso);

test("country names, codes and aliases map to the page slugs", () => {
  assert.equal(countrySlug("Japan"), "japan");
  assert.equal(countrySlug("jp"), "japan");
  assert.equal(countrySlug("South Korea"), "south-korea");
  assert.equal(countrySlug("south_korea"), "south-korea");
  assert.equal(countrySlug("GB"), "uk");
  assert.equal(countrySlug("United States"), "usa");
  assert.equal(countrySlug("Dubai"), "uae");
  assert.equal(countrySlug("Narnia"), null);
  assert.equal(countrySlug("x".repeat(80)), null);
});

test("the countries added on 2026-12-20 are the ones the price generator writes", async () => {
  assert.equal(countrySlug("Rwanda"), "rwanda");
  assert.equal(countrySlug("TL"), "timor-leste");
  assert.equal(countrySlug("East Timor"), "timor-leste");
  assert.equal(countrySlug("guinea_bissau"), "guinea-bissau");
  assert.equal(countrySlug("Hong Kong"), "hong-kong");
  assert.equal(countrySlug("KSA"), "saudi-arabia");
  assert.equal(countrySlug("Brazil"), null);
  // The door reads /services/esim/<slug>/plans.json: every slug must be one prices.py writes a file for.
  const { readFileSync } = await import("node:fs");
  const prices = readFileSync(new URL("../../services/guides/prices.py", import.meta.url), "utf8");
  const written = new Set([...prices.matchAll(/^    '([a-z-]+)': \('[a-z]{2}',/gm)].map((m) => m[1]).concat("japan"));
  const { ESIM_COUNTRIES } = await import("../src/esim.js");
  assert.deepEqual(Object.keys(ESIM_COUNTRIES).sort(), [...written].sort());
  assert.equal(Object.keys(ESIM_COUNTRIES).length, 38);
});

test("prices for a country: both sellers, the cheaper one, the source and the disclosure", async () => {
  const s = esimPrices({ fetchImpl: answer(200, FILE), now: at("2026-12-20T01:00:00Z") });
  const [status, body] = await s.handle({ country: "Japan" });
  assert.equal(status, 200);
  assert.equal(answer.last, "https://modelmarket.dev/services/esim/japan/plans.json");
  assert.equal(body.status, "ok");
  assert.equal(body.country, "Japan");
  assert.equal(body.checked, "2026-12-19T18:59:00.000Z");
  assert.equal(body.stale, false);
  assert.deepEqual(body.plans[0], { data_gb: 1, days: 7, tutu: { usd: 1.89, url: FILE.plans[0].tutu.url },
                                    atli: { usd: 4.99, url: FILE.plans[0].atli.url }, cheaper: "tutu" });
  assert.equal(body.plans[1].tutu, null);
  assert.equal(body.plans[1].cheaper, null);
  assert.match(body.disclosure, /commission/);
  assert.equal(body.page, "https://modelmarket.dev/services/esim/japan");
});

test("an old file is marked stale, not hidden", async () => {
  const s = esimPrices({ fetchImpl: answer(200, FILE), now: at("2026-12-22T00:00:00Z") });
  const [, body] = await s.handle({ country: "jp" });
  assert.equal(body.stale, true);
});

test("missing or unknown country, broken or foreign files are refused", async () => {
  const s = esimPrices({ fetchImpl: answer(200, FILE) });
  assert.equal((await s.handle({}))[1].status, "input_required");
  const [status, body] = await s.handle({ country: "Narnia" });
  assert.equal(status, 400);
  assert.equal(body.error, "unknown_country");
  const foreign = structuredClone(FILE);
  foreign.plans[0].tutu.url = "https://evil.example/esim";
  assert.equal((await esimPrices({ fetchImpl: answer(200, foreign) }).handle({ country: "Japan" }))[1].error, "prices_unreadable");
  assert.equal((await esimPrices({ fetchImpl: answer(200, { plans: [] }) }).handle({ country: "Japan" }))[1].error, "prices_unreadable");
  assert.equal((await esimPrices({ fetchImpl: answer(404, {}) }).handle({ country: "Japan" }))[1].error, "prices_unavailable");
  const down = esimPrices({ fetchImpl: async () => { throw new Error("down"); } });
  assert.equal((await down.handle({ country: "Japan" }))[0], 502);
});
