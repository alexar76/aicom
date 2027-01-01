import { createHash, randomBytes } from "node:crypto";
import express from "express";
import { failure, paramsOf } from "./a2mcp.js";
import { buildServices, callerIdFor, WARDEN_VERSION } from "./services.js";
import { hearthServices } from "./hearth.js";
import { hubServices } from "./hub.js";
import { partnerServices } from "./partners.js";
import { esimPrices } from "./esim.js";
import { openapiDocument, priceOf, wellKnownManifest } from "./x402.js";
import { mountTools } from "./web/routes.js";
import { mountReview } from "./web/review.js";
import { clientFamily, isUserTraffic, mountMcp } from "./mcp/server.js";

/** The paying wallet named inside an x402 payment header (base64 JSON), lower-cased, or "". */
export function payerOf(header) {
  try {
    const doc = JSON.parse(Buffer.from(String(header), "base64").toString("utf8"));
    const from = doc?.payload?.authorization?.from ?? doc?.payload?.from ?? "";
    return /^0x[0-9a-fA-F]{40}$/.test(from) ? from.toLowerCase() : "";
  } catch {
    return "";
  }
}

/** The authorization's validBefore in epoch seconds, or 0 when the header names none. */
export function validBeforeOf(header) {
  try {
    const doc = JSON.parse(Buffer.from(String(header), "base64").toString("utf8"));
    const v = Number(doc?.payload?.authorization?.validBefore ?? 0);
    return Number.isFinite(v) && v > 0 ? v : 0;
  } catch {
    return 0;
  }
}

// The paywall settles only after the handler answers, and the handler has already bought the
// call upstream (hub credit, a hearth sale). An authorization that expires while the handler
// runs, or one its payer cancels or underfunds before settle, leaves that cost with the
// gateway and the buyer with nothing to pay (audit 2026-11-11, deposits-x402-6). So: refuse an
// authorization that cannot outlive the slowest upstream call, and give a wallet whose payment
// failed to settle after it was served a cooldown, so the loss cannot be repeated at the rate
// limit. A stock client signs validBefore = now + maxTimeoutSeconds (60 s).
export const MIN_AUTHORIZATION_LIFETIME_S = 45;
export const FAILED_SETTLE_COOLDOWN_MS = 60 * 60_000;

// Only a failure the payer caused earns the cooldown: the authorization was used or cancelled
// elsewhere, or the wallet no longer holds the money. A facilitator outage (502), a timeout or
// our own error left an honest wallet locked out for an hour (review of 2026-11-11).
const PAYER_FAULT = /nonce_already_used|insufficient_balance|insufficient_funds|transaction_simulation_failed|transaction_failed/;

/** The settle failure reason the paywall put in PAYMENT-RESPONSE, or "". */
export function settleFailureReason(res) {
  const raw = res.getHeader("PAYMENT-RESPONSE") || res.getHeader("X-PAYMENT-RESPONSE") || "";
  if (!raw) return "";
  try {
    const doc = JSON.parse(Buffer.from(String(raw), "base64").toString("utf8"));
    return String(doc?.errorReason || "");
  } catch {
    return "";
  }
}

export function isPayerFault(status, reason) {
  return status === 402 && PAYER_FAULT.test(String(reason || ""));
}

/** Fixed-window counter per caller and service; in memory, because one process serves it. */
function rateLimiter(perMinute, now) {
  const windows = new Map();
  return (key) => {
    const minute = Math.floor(now() / 60_000);
    const w = windows.get(key);
    if (!w || w.minute !== minute) {
      if (windows.size > 50_000) windows.clear();  // bounded: a flood of addresses cannot grow it forever
      windows.set(key, { minute, n: 1 });
      return true;
    }
    w.n += 1;
    return w.n <= perMinute;
  };
}

/**
 * The paywall with its challenge in the 402 body as well as the PAYMENT-REQUIRED header.
 * x402 V2 answers with an empty body and the challenge in the header only; probes that read the
 * body saw no x402Version and no accepts — Karatum rated HISTOR and WARDEN "did not answer as
 * x402" for a 402 that carried a valid challenge (2026-10-23). Only an empty 402 body is filled,
 * and only from the header the paywall itself set.
 */
function challengeInBody(middleware) {
  return (req, res, next) => {
    const json = res.json.bind(res);
    res.json = (body) => {
      res.json = json;
      const header = res.statusCode === 402 ? res.getHeader("payment-required") : null;
      if (header && body && typeof body === "object" && !Array.isArray(body) && !Object.keys(body).length) {
        try { body = JSON.parse(Buffer.from(String(header), "base64").toString("utf8")); } catch { /* keep {} */ }
      }
      return json(body);
    };
    return middleware(req, res, next);
  };
}

export function createApp({
  historUrl = "https://histor.modelmarket.dev",
  fetchImpl = globalThis.fetch,
  timeoutMs = 12_000, // per attempt; histor-check tries twice (src/services.js)
  perMinute = 30,
  publicUrl = "",
  // nginx reaches a published container through docker-proxy, so the peer is the bridge gateway
  // (172.16/12), not loopback. Trusting only loopback put every caller in one rate-limit bucket.
  trustProxy = "loopback, uniquelocal",
  // Optional x402 paywall from src/x402.js: adds paid twins at POST /x402/<service>.
  paywall = null,
  // Key for the buyer id sent to HISTOR (CALLER_ID_SECRET). Without one, a random key per process:
  // ids stay stable for its lifetime and mean nothing outside it.
  callerSecret = randomBytes(32),
  // Free histor-check calls across all callers, kept under HISTOR's 300/min ceiling for us.
  freeHistorPerMinute = 200,
  now = () => Date.now(),
  // The hub the paid capability twins buy from, and the gateway's credit-account key there.
  hubUrl = "https://modelmarket.dev",
  hubApiKey = "",
  // The hearth two HESTIA agents are bought from (src/hearth.js), and this gateway's seller key there.
  hearthUrl = "https://hestia.modelmarket.dev",
  hearthApiKey = "",
  // The free pages for people at /tools/ (src/web): checks per minute per address and tool, and
  // the HESTIA agents' shared free budget across everyone (they run in the hearth's sandbox).
  webPerMinute = 10,
  freeHearthPerMinute = 60,
  // Google Search Console's HTML-tag token for the https://modelmarket.dev/tools/ property (public).
  siteVerification = "",
  vet402Badge, // tests pass a stub; production fetches vet402's badge (src/web/vet402.js)
  // Sellers' review before publication (src/web/review.js): {id: {token, name, rule}}, the gate's
  // Bearer token, and the store. Without all three nothing under /tools/review exists.
  reviewSellers = {},
  reviewAdminToken = "",
  reviewStore = null,
  // Our own addresses (AICOM_OWN_IPS on the host): left out of the MCP request counters.
  ownIps = new Set(),
  // Where the eSIM price files are served (services/guides/prices.py writes them).
  pricesUrl = "https://modelmarket.dev",
  // Start the tool-list counter's worker at boot and keep it (src/toolcost.js); the server does.
  warmToolCounter = false,
} = {}) {
  const services = buildServices({ historUrl: historUrl.replace(/\/+$/, ""), fetchImpl, timeoutMs, freePerMinute: freeHistorPerMinute, now,
                                   warmCounter: warmToolCounter });
  // Paid-only twins of the hub's capabilities, when the gateway has a hub account (src/hub.js).
  for (const s of hubServices({ hubUrl, apiKey: hubApiKey, fetchImpl })) services.set(s.id, s);
  // Partner jobs the caller pays the provider for (src/partners.js): quotes only, no money here.
  for (const s of partnerServices({ fetchImpl, timeoutMs, now })) services.set(s.id, s);
  // Travel eSIM prices from the files beside modelmarket.dev's country pages (src/esim.js): a read, no money.
  const esim = esimPrices({ fetchImpl, now, pricesUrl });
  services.set(esim.id, esim);
  for (const s of hearthServices({ hearthUrl, apiKey: hearthApiKey, sellerUrl: publicUrl, fetchImpl,
                                   freePerMinute: freeHearthPerMinute, now })) services.set(s.id, s);
  const allow = rateLimiter(perMinute, now);
  const app = express();
  app.disable("x-powered-by");
  app.set("trust proxy", trustProxy);  // behind the host's nginx: the caller is X-Forwarded-For
  // Before the JSON parser below: the review page posts an ordinary url-encoded form.
  mountReview(app, { sellers: reviewSellers, adminToken: reviewAdminToken, store: reviewStore,
                     origin: publicUrl || "https://modelmarket.dev", now });
  // Any content type: agents send JSON without always saying so. An empty body is skipped.
  app.use(express.json({ limit: "1mb", type: () => true }));

  app.get("/health", (_req, res) => res.json({ ok: true, services: [...services.keys()], warden: WARDEN_VERSION }));

  // Machine-readable list of what this endpoint sells, with each service's parameters.
  app.get("/a2mcp", (_req, res) => {
    res.json({
      provider: "AIMarket (modelmarket.dev)",
      services: [...services.values()].map((s) => ({
        id: s.id,
        endpoint: `${publicUrl}/a2mcp/${s.id}`,
        methods: s.methods,
        price: s.paidOnly ? `x402 only, ${priceOf(s.id)}` : "free",
        fields: s.fields,
        ...(paywall && paywall.paths.includes(`POST /x402/${s.id}`)
          ? { x402: { endpoint: `${publicUrl}/x402/${s.id}`, method: "POST", price: priceOf(s.id, paywall.price),
                      network: paywall.network, asset: "USDC", payTo: paywall.payTo } }
          : {}),
      })),
    });
  });

  app.all("/a2mcp/:service", async (req, res) => {
    const service = services.get(req.params.service);
    if (!service) return res.status(404).json({ status: "error", error: "unknown_service", services: [...services.keys()] });
    if (!service.methods.includes(req.method)) {
      return res.status(405).set("Allow", service.methods.join(", "))
        .json(failure(service, "method_not_allowed", `use ${service.methods.join(" or ")}`));
    }
    const ip = req.ip || "unknown";
    if (!allow(`${service.id}|${ip}`)) {
      return res.status(429).set("Retry-After", "60").json(failure(service, "rate_limited", `at most ${perMinute} calls a minute`));
    }
    try {
      const [status, body] = await service.handle(paramsOf(req), { callerId: callerIdFor(ip, callerSecret) });
      return res.status(status).json(body);
    } catch {
      return res.status(500).json(failure(service, "internal_error", "the service failed; try again"));
    }
  });

  // Free MCP servers by topic (src/mcp): before the pages, whose router answers 404 for the rest of /tools/.
  const counters = {};
  const mcpToolsByService = mountMcp(app, {
    counters,
    services,
    hub: { base: hubUrl.replace(/\/+$/, ""), apiKey: hubApiKey, fetchImpl, timeoutMs: 30_000 },
    origin: publicUrl || "https://modelmarket.dev",
    callerIdOf: (ip) => callerIdFor(ip, callerSecret),
    ownIps,
    now,
  });

  // The people's pages and their API. Before the paywall: nothing under /tools/ is ever paid.
  mountTools(app, {
    services,
    allow: rateLimiter(webPerMinute, now),
    countHistory(req, example, verdict, coverage) {
      const ua = req.get("user-agent");
      if (!isUserTraffic({ own: ownIps.has(req.ip), names: [ua] })) return;
      const key = `histor:web:dates:${example ? "sample" : "custom"}:${verdict}:${coverage}`;
      const family = clientFamily(ua);
      counters[key] ??= {};
      counters[key][family] = (counters[key][family] || 0) + 1;
    },
    callerIdOf: (ip) => callerIdFor(ip, callerSecret),
    origin: publicUrl || "https://modelmarket.dev",
    verification: siteVerification,
    badge: vet402Badge,
  });

  if (paywall) {
    // Machine-readable description of the paid routes. The hub folds it into the origin's
    // /openapi.json (AIMARKET_OPENAPI_MERGE_URLS), which is where x402 indexers read it.
    const paidIds = () => paywall.paths.map((p) => p.replace("POST /x402/", ""));
    const guard = challengeInBody((req, res, next) => paywall.middleware(req, res, next));
    app.get("/x402/openapi.json", (_req, res) => {
      res.json(openapiDocument({ publicUrl, payTo: paywall.payTo, serviceIds: paidIds(), mcpToolsByService }));
    });
    // The x402 capability manifest (draft-hawkins-x402-dns-discovery), served at
    // /.well-known/x402 by the origin's nginx.
    app.get(["/.well-known/x402", "/x402/well-known.json"], (_req, res) => {
      res.set("Cache-Control", "public, max-age=3600").json(wellKnownManifest({ publicUrl, serviceIds: paidIds(), offerReceipt: paywall.offerReceipt }));
    });
    // A paid route is POST-only, but an unpaid GET gets the same 402 a POST gets. Probes send a
    // GET: our 404 there read as down every day — agenteconomy.report rated us D at 0 % uptime,
    // Karatum "unreachable" (2026-10-21). A 405 satisfied agenteconomy, which then POSTs, but
    // Karatum takes only a 402 to the GET. A GET carrying a payment is never verified or
    // settled: it gets the 405. Unknown names still get the 404.
    app.all("/x402/:service", (req, res, next) => {
      if (req.method !== "GET" && req.method !== "HEAD") return next();
      if (!paidIds().includes(req.params.service)) return next();
      const service = services.get(req.params.service) || { id: req.params.service };
      const refuse = () => res.status(405).set("Allow", "POST")
        .json(failure(service, "method_not_allowed", "use POST with a JSON body; it answers 402 with the price until paid"));
      if (req.get("payment-signature") || req.get("x-payment")) return refuse();
      res.set("Allow", "POST");
      // The paywall matches "POST /x402/<id>": shown as a POST, the unpaid GET gets its challenge
      // (or its 503 while the facilitator is down). Without a payment it never calls next().
      const method = req.method;
      req.method = "POST";
      return guard(req, res, () => { req.method = method; refuse(); });
    });
    // The middleware answers 402 for the configured routes until a valid payment arrives, and
    // settles only when the handler answers below 400 — so a refused request costs nothing.
    // The per-caller limit runs BEFORE the paywall: the middleware asks the CDP facilitator to
    // verify every payment it is shown, under our API key, so a limit after it would let anyone
    // spend our facilitator quota with copied payment headers.
    app.post("/x402/:service", (req, res, next) => {
      const service = services.get(req.params.service);
      if (!service) return next();
      if (!allow(`x402|${service.id}|${req.ip || "unknown"}`)) {
        return res.status(429).set("Retry-After", "60").json(failure(service, "rate_limited", `at most ${perMinute} calls a minute`));
      }
      return next();
    });
    // One payment, one call in flight. The paywall verifies on entry and settles only after the
    // handler answers, and the handler spends upstream (hub credit, seller keys) before that:
    // N concurrent requests carrying the same payment header — or N authorizations from a
    // wallet that can cover one — all passed verify, all ran, and at most one settled.
    const inFlight = new Set();
    const failedSettles = new Map();   // payer → until (ms); bounded below
    app.post("/x402/:service", (req, res, next) => {
      const header = String(req.get("payment-signature") || req.get("x-payment") || "");
      if (!header) return next();
      const service = services.get(req.params.service) || { id: req.params.service };
      const payer = payerOf(header);
      const until = payer ? failedSettles.get(payer) || 0 : 0;
      if (until > now()) {
        return res.status(403).set("Retry-After", String(Math.ceil((until - now()) / 1000))).json(
          failure(service, "payment_failed_recently",
                  "a payment from this wallet was served but did not settle; try again later"));
      }
      const validBefore = validBeforeOf(header);
      if (validBefore && validBefore * 1000 < now() + MIN_AUTHORIZATION_LIFETIME_S * 1000) {
        return res.status(400).json(
          failure(service, "authorization_expires_too_soon",
                  `sign an authorization valid for at least ${MIN_AUTHORIZATION_LIFETIME_S} s: it is settled after the call answers`));
      }
      const keys = [`h:${createHash("sha256").update(header).digest("hex")}`];
      if (payer) keys.push(`p:${payer}`);
      if (keys.some((k) => inFlight.has(k))) {
        return res.status(409).set("Retry-After", "5").json(
          failure(service, "payment_in_flight",
                  "a call paid by this payment or wallet is still running; retry when it answers"));
      }
      keys.forEach((k) => inFlight.add(k));
      let released = false;
      const release = () => { if (!released) { released = true; keys.forEach((k) => inFlight.delete(k)); } };
      res.on("finish", () => {
        // The handler answered below 400 (so it bought the call upstream) and the client got
        // something else: the paywall's settle failed and replaced the answer.
        const served = res.locals.servedStatus;
        if (served && served < 400 && res.statusCode !== served) {
          const reason = settleFailureReason(res);
          const fault = isPayerFault(res.statusCode, reason);
          if (fault && payer) {
            if (failedSettles.size > 10_000) failedSettles.clear();
            failedSettles.set(payer, now() + FAILED_SETTLE_COOLDOWN_MS);
          }
          console.error(`x402: ${service.id} was served to ${payer || "an unknown payer"} and its payment did `
                        + `not settle (answered ${res.statusCode}, ${reason || "no reason"}); the upstream cost `
                        + `stays with the gateway${fault ? "; the wallet waits an hour" : ""}`);
        }
        release();
      });
      res.on("close", release);
      return next();
    });
    app.use(guard);
    app.post("/x402/:service", async (req, res) => {
      const service = services.get(req.params.service);
      if (!service) return res.status(404).json({ status: "error", error: "unknown_service", services: [...services.keys()] });
      const ip = req.ip || "unknown";
      try {
        const [status, body] = await service.handle(paramsOf(req), { callerId: callerIdFor(ip, callerSecret), paid: true });
        // A paid call with missing parameters is refused, not answered: 200 would be settled.
        const answered = body?.status === "input_required" ? 400 : status;
        res.locals.servedStatus = answered;
        return res.status(answered).json(body);
      } catch {
        return res.status(500).json(failure(service, "internal_error", "the service failed; try again"));
      }
    });
  }

  app.use((req, res) => res.status(404).json({ status: "error", error: "not_found", see: "/a2mcp" }));
  // Malformed JSON or an oversized body arrives here from express.json().
  // eslint-disable-next-line no-unused-vars
  app.use((err, _req, res, _next) => {
    const status = err?.status === 413 ? 413 : 400;
    res.status(status).json({ status: "error", error: status === 413 ? "body_too_large" : "bad_json",
                              message: status === 413 ? "body is limited to 1 MB" : "body must be JSON" });
  });
  return app;
}
