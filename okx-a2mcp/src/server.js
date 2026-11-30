import { readFileSync } from "node:fs";
import { createApp } from "./app.js";
import { createReviewStore } from "./web/review.js";
import { offerReceiptSigner, resilientPaywall } from "./x402.js";

const port = Number(process.env.PORT || 9480);
const host = process.env.HOST || "127.0.0.1";
const publicUrl = (process.env.PUBLIC_URL || "").replace(/\/+$/, "");

// x402 is on only when both a CDP key file and a receiving address are configured. Building it
// needs the facilitator; a failure there is retried in the background and never stops the free routes.
const paywall = resilientPaywall({
  keyFile: process.env.CDP_KEY_FILE,
  payTo: process.env.X402_PAY_TO,
  price: process.env.X402_PRICE || "$0.001",
  publicUrl,
  // Signed offers on the 402 and signed receipts on paid answers, when the host holds the key.
  offerReceipt: offerReceiptSigner(process.env.OFFER_RECEIPT_KEY_FILE),
  // The hub capability twins are listed only when the gateway has a hub account to buy with.
  serviceIds: ["histor-check", "warden-scan",
    ...(process.env.HUB_API_KEY_FILE ? ["weather-now", "air-quality-now", "nearby-sensors", "fair-random"] : []),
    // Two HESTIA agents, when the gateway holds a seller key on the hearth (src/hearth.js).
    ...(process.env.HEARTH_API_KEY_FILE ? ["x402-check", "mcp-diff"] : [])],
});

// Sellers' review before publication (src/web/review.js): the sellers' private tokens and the gate's
// token are files beside the other secrets; the answers live on a docker volume. All or nothing.
const review = process.env.REVIEW_SELLERS_FILE && process.env.REVIEW_ADMIN_TOKEN_FILE && process.env.REVIEW_DATA_FILE
  ? {
      reviewSellers: JSON.parse(readFileSync(process.env.REVIEW_SELLERS_FILE, "utf8")).sellers || {},
      reviewAdminToken: readFileSync(process.env.REVIEW_ADMIN_TOKEN_FILE, "utf8").trim(),
      reviewStore: createReviewStore({ file: process.env.REVIEW_DATA_FILE }),
    }
  : {};

const app = createApp({
  ...review,
  historUrl: process.env.HISTOR_URL || "https://histor.modelmarket.dev",
  publicUrl,
  perMinute: Number(process.env.RATE_PER_MINUTE || 30),
  ...(process.env.TRUST_PROXY ? { trustProxy: process.env.TRUST_PROXY } : {}),
  // The buyer-id key from a mounted file (CALLER_ID_SECRET_FILE), so it stays out of `docker inspect`.
  ...(process.env.CALLER_ID_SECRET_FILE ? { callerSecret: readFileSync(process.env.CALLER_ID_SECRET_FILE, "utf8").trim() }
    : process.env.CALLER_ID_SECRET ? { callerSecret: process.env.CALLER_ID_SECRET } : {}),
  ...(process.env.FREE_HISTOR_PER_MINUTE ? { freeHistorPerMinute: Number(process.env.FREE_HISTOR_PER_MINUTE) } : {}),
  // The gateway's hub credit-account key, from a mounted file like the other secrets.
  ...(process.env.HUB_API_KEY_FILE ? { hubApiKey: readFileSync(process.env.HUB_API_KEY_FILE, "utf8").trim() } : {}),
  ...(process.env.HUB_URL ? { hubUrl: process.env.HUB_URL } : {}),
  // The gateway's seller key on the hearth, from a mounted file like the other secrets.
  ...(process.env.HEARTH_API_KEY_FILE ? { hearthApiKey: readFileSync(process.env.HEARTH_API_KEY_FILE, "utf8").trim() } : {}),
  ...(process.env.HEARTH_URL ? { hearthUrl: process.env.HEARTH_URL } : {}),
  // The free pages at /tools/: checks a minute per address and tool, and the HESTIA agents' shared budget.
  ...(process.env.WEB_PER_MINUTE ? { webPerMinute: Number(process.env.WEB_PER_MINUTE) } : {}),
  ...(process.env.FREE_HEARTH_PER_MINUTE ? { freeHearthPerMinute: Number(process.env.FREE_HEARTH_PER_MINUTE) } : {}),
  ...(process.env.GOOGLE_SITE_VERIFICATION ? { siteVerification: process.env.GOOGLE_SITE_VERIFICATION.trim() } : {}),
  paywall,
  warmToolCounter: true,
  ownIps: new Set((process.env.AICOM_OWN_IPS || "").split(",").map((v) => v.trim()).filter(Boolean)),
});
app.listen(port, host, () =>
  console.log(`okx-a2mcp listening on ${host}:${port}` +
    (paywall ? `; x402 ${paywall.price} on ${paywall.network} to ${paywall.payTo}: ${paywall.paths.join(", ")}${paywall.state.ready ? "" : " (starting)"}` : "; x402 off")),
);
