// Travel eSIM prices, Tutu against Atli, for the countries of modelmarket.dev/services/esim (owner, 2026-12-19:
// list each service on its own where agents look). The offers come from the JSON the price generator writes next to
// each country page twice a day (services/guides/prices.py, 02:15 and 14:15 UTC): read from the sellers' public
// sites, the same numbers a person sees on the page. This service only reads that file. It buys nothing; the links
// lead to the sellers' checkouts, where the final price is shown. Tutu identifies us with src=aimarket, Atli links
// carry our referral code: ModelMarket may earn a commission on Atli purchases, and the answer says so.
import { failure, inputRequired, ok } from "./a2mcp.js";

export const ESIM_COUNTRIES = {
  france: ["fr", "France"], germany: ["de", "Germany"], indonesia: ["id", "Indonesia", "bali"], italy: ["it", "Italy"],
  japan: ["jp", "Japan"], netherlands: ["nl", "Netherlands", "holland"], portugal: ["pt", "Portugal"],
  "south-korea": ["kr", "South Korea", "korea", "republic of korea"], spain: ["es", "Spain"], thailand: ["th", "Thailand"],
  turkey: ["tr", "Turkey", "türkiye", "turkiye"], uae: ["ae", "United Arab Emirates", "emirates", "dubai"],
  uk: ["gb", "United Kingdom", "great britain", "britain", "england"], usa: ["us", "United States", "america", "united states of america"],
  // 2026-12-20: the 24 countries added to modelmarket.dev/services/esim that day (prices.py TRIPS).
  india: ["in", "India"], "saudi-arabia": ["sa", "Saudi Arabia", "saudi", "ksa"], pakistan: ["pk", "Pakistan"],
  rwanda: ["rw", "Rwanda"], bhutan: ["bt", "Bhutan"], "timor-leste": ["tl", "Timor-Leste", "east timor"],
  dominica: ["dm", "Dominica"], tajikistan: ["tj", "Tajikistan"], "south-africa": ["za", "South Africa"],
  "guinea-bissau": ["gw", "Guinea-Bissau"], morocco: ["ma", "Morocco"], "french-guiana": ["gf", "French Guiana"],
  hungary: ["hu", "Hungary"], malawi: ["mw", "Malawi"], martinique: ["mq", "Martinique"], canada: ["ca", "Canada"],
  azerbaijan: ["az", "Azerbaijan"], kazakhstan: ["kz", "Kazakhstan"], mozambique: ["mz", "Mozambique"],
  "hong-kong": ["hk", "Hong Kong"], vietnam: ["vn", "Vietnam", "viet nam"], argentina: ["ar", "Argentina"],
  peru: ["pe", "Peru"], china: ["cn", "China"],
};
// A file older than this is answered with stale: true. The generator runs every 12 hours and keeps the last
// verified file when a seller fails.
const STALE_MS = 36 * 3600 * 1000;
const CHECKED_RE = /^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}) UTC$/;
const SELLER_URL = { tutu: "https://tutuesim.com/en/esim/", atli: "https://app.heyatli.com/explore/" };

export function countrySlug(value) {
  const key = String(value ?? "").trim().toLowerCase().replace(/[_\s]+/g, " ");
  if (!key || key.length > 60) return null;
  for (const [slug, [code, name, ...more]] of Object.entries(ESIM_COUNTRIES)) {
    if ([slug, slug.replace("-", " "), code, name.toLowerCase(), ...more].includes(key)) return slug;
  }
  return null;
}

function offer(raw, seller) {
  if (!raw) return null;
  const cents = raw.cents;
  if (!Number.isInteger(cents) || cents <= 0 || cents > 100_000 || typeof raw.url !== "string" || !raw.url.startsWith(SELLER_URL[seller])) {
    throw new Error("bad offer");
  }
  return { usd: cents / 100, url: raw.url };
}

export function esimPrices({ fetchImpl, timeoutMs = 8_000, now = () => Date.now(), pricesUrl = "https://modelmarket.dev" }) {
  const base = pricesUrl.replace(/\/+$/, "");
  const service = {
    id: "esim-prices",
    methods: ["GET", "POST"],
    fields: [
      { name: "country", type: "string", required: true,
        description: `destination: ${Object.values(ESIM_COUNTRIES).map((c) => c[1]).join(", ")} (name or ISO code)` },
    ],
  };
  service.handle = async (params) => {
    if (params.country === undefined || params.country === "") {
      return [200, inputRequired(service, "send country, for example Japan or jp")];
    }
    const slug = countrySlug(params.country);
    if (!slug) {
      return [400, failure(service, "unknown_country", `prices are kept for ${Object.values(ESIM_COUNTRIES).map((c) => c[1]).join(", ")}`)];
    }
    let res;
    try {
      res = await fetchImpl(`${base}/services/esim/${slug}/plans.json`, {
        headers: { accept: "application/json", "user-agent": "okx-a2mcp/0.1 (+https://modelmarket.dev)" },
        redirect: "error", signal: AbortSignal.timeout(timeoutMs),
      });
    } catch {
      return [502, failure(service, "prices_unreachable", "the price file did not answer; try again")];
    }
    if (!res.ok) return [502, failure(service, "prices_unavailable", `the price file answered ${res.status}`)];
    let data;
    let plans;
    try {
      data = await res.json();
      const when = CHECKED_RE.exec(String(data?.checked ?? ""));
      if (!when || !Array.isArray(data.plans) || !data.plans.length) throw new Error("bad file");
      data.checkedAt = Date.parse(`${when[1]}T${when[2]}:00Z`);
      plans = data.plans.map((p) => {
        if (!Number.isInteger(p.gb) || !Number.isInteger(p.days)) throw new Error("bad plan");
        const tutu = offer(p.tutu, "tutu");
        const atli = offer(p.atli, "atli");
        const cheaper = tutu && atli ? (tutu.usd < atli.usd ? "tutu" : atli.usd < tutu.usd ? "atli" : "same") : null;
        return { data_gb: p.gb, days: p.days, tutu, atli, cheaper };
      });
    } catch {
      return [502, failure(service, "prices_unreadable", "the price file was not in the expected form")];
    }
    const [, name] = ESIM_COUNTRIES[slug];
    return [200, ok(service, {
      country: name,
      checked: new Date(data.checkedAt).toISOString(),
      stale: now() - data.checkedAt > STALE_MS,
      plans,
      networks: Array.isArray(data.networks) ? data.networks.filter((n) => typeof n === "string").slice(0, 5) : [],
      page: `https://modelmarket.dev/services/esim/${slug}`,
      how: "Read from Tutu's and Atli's public sites twice a day (02:15 and 14:15 UTC). Prices in USD; the seller's checkout shows the final price. A missing seller had no plan of that size.",
      disclosure: "Links lead to the sellers. Tutu links carry src=aimarket; Atli links carry ModelMarket's referral code, and ModelMarket may earn a commission on Atli purchases. ModelMarket sells nothing here and takes no payment.",
    })];
  };
  return service;
}
