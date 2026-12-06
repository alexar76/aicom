// Paid twins of the free A2MCP services, for agents that pay over x402: USDC on Base, verified and
// settled by the CDP facilitator, described for the CDP Bazaar so wallets can discover them.
//
// The facilitator authenticates with a CDP secret API key. It is read from a JSON file
// ({id, privateKey}, as the CDP portal downloads it) and passed to the SDK in memory, so it never
// appears in the container's environment or in `docker inspect`.
import { createPrivateKey, createPublicKey, sign } from "node:crypto";
import { readFileSync } from "node:fs";
import { HEARTH_TOOLS } from "./hearth.js";
import { HUB_TOOLS } from "./hub.js";
import { STATIC_SCAN_RULESET_VERSION, WARDEN_VERSION } from "./services.js";

const BASE_MAINNET = "eip155:8453";

// The JSON Schema of each paid route's 200 answer, so a buyer can validate what it paid for. Every
// answer is {status: "ok", service, ...}; fields the gateway does not shape itself (a hub capability's
// result) are typed as far as the gateway guarantees them and left open beyond that.
const okSchema = (id, properties, required = []) => ({
  type: "object",
  properties: { status: { type: "string", const: "ok" }, service: { type: "string", const: id }, ...properties },
  required: ["status", "service", ...required],
});
const NULLABLE_STRING = { type: ["string", "null"] };
const HISTOR_CHECK_SCHEMA = okSchema("histor-check", {
  source: { type: "string", description: "the HISTOR instance that answered" },
  check: {
    type: "object",
    description: "HISTOR's signed answer, histor.check/v1 (https://github.com/alexar76/histor/blob/main/docs/api.md)",
    properties: {
      type: { type: "string", const: "histor.check/v1" },
      checkedAt: { type: "string", description: "ISO 8601 UTC" },
      issuer: { type: "string", description: "did:key of the log" },
      query: { type: "object" },
      target: { type: ["object", "null"], description: "the server HISTOR knows by this endpoint or name" },
      observed: { type: ["object", "null"], description: "HISTOR's latest observation of its tool set" },
      match: { type: "string", enum: ["same", "different", "previously-observed", "same-other-revision", "not-observed", "not-listed", "no-digest", "undigestible"] },
      note: { type: "string" },
      patternScan: { type: "object", properties: { status: { type: "string" } } },
      log: { type: "object", description: "the signed tree head the answer was given under" },
      signature: { type: "object" },
    },
    required: ["type", "checkedAt", "match"],
  },
}, ["source", "check"]);
const WARDEN_SCAN_SCHEMA = okSchema("warden-scan", {
  engine: {
    type: "object",
    properties: { package: { type: "string" }, ruleset: { type: "object", properties: { version: { type: "string" }, digest: { type: "string" } } } },
    required: ["package"],
  },
  verdict: {
    type: "object",
    properties: {
      allow: { type: "boolean" },
      score: { type: "number", minimum: 0, maximum: 1 },
      decidedBy: NULLABLE_STRING,
      blockedTools: { type: "array", items: { type: "string" } },
      allowedTools: { type: "array", items: { type: "string" } },
      findings: {
        type: "array",
        items: {
          type: "object",
          properties: {
            gate: { type: "string" }, code: { type: "string" }, severity: { type: "string" }, tool: NULLABLE_STRING,
            advisory: { type: "boolean" }, message: { type: "string" },
          },
          required: ["gate", "code", "severity", "message"],
        },
      },
    },
    required: ["allow", "score", "findings"],
  },
  scope: { type: "string" },
}, ["engine", "verdict"]);
const SIGNAL = {
  type: "object",
  properties: { severity: { type: "string" }, kind: { type: "string" }, tool: NULLABLE_STRING, where: { type: "string" }, evidence: { type: "string" } },
  required: ["severity", "kind"],
};
/** The HESTIA agents' own answers (hestia-agents/agents/<name>/handler.py), under result. */
const HEARTH_RESULT_SCHEMAS = {
  "x402-check": {
    type: "object",
    properties: {
      verdict: { type: "string", enum: ["valid", "invalid"] },
      failed: { type: "array", items: { type: "string" } },
      // ok is null for a check the input leaves undecided; only false counts as failed.
      checks: { type: "array", items: { type: "object", properties: { check: { type: "string" }, ok: { type: ["boolean", "null"] }, detail: {} }, required: ["check", "ok"] } },
      signer: NULLABLE_STRING,
      primary_type: NULLABLE_STRING,
      authorization: { type: "object" },
      domain: { type: "object" },
      digest: NULLABLE_STRING,
    },
    required: ["verdict"],
  },
  "mcp-diff": {
    type: "object",
    properties: {
      verdict: { type: "string", enum: ["unchanged", "changed", "review", "suspicious"] },
      summary: {
        type: "object",
        properties: {
          added: { type: "array", items: { type: "string" } },
          removed: { type: "array", items: { type: "string" } },
          modified: { type: "array", items: { type: "string" } },
          unchanged: { type: "integer" },
        },
      },
      signals: { type: "array", items: SIGNAL },
      new_addresses: { type: "array", items: { type: "object", properties: { address: { type: "string" }, kind: { type: "string" } }, required: ["address"] } },
      changes: { type: "array", items: { type: "object" } },
      digests: { type: "object", properties: { old: NULLABLE_STRING, new: NULLABLE_STRING } },
    },
    required: ["verdict"],
  },
};
const HEARTH_RESULT_EXAMPLES = {
  "x402-check": { verdict: "valid", failed: [], checks: [{ check: "signature recovers to from", ok: true, detail: null }] },
  "mcp-diff": { verdict: "unchanged", summary: { added: [], removed: [], modified: [], unchanged: 3 }, signals: [], new_addresses: [], changes: [] },
};

/** Bazaar metadata per service: what an agent sees before it pays. */
const LISTING = {
  "histor-check": {
    description:
      "HISTOR pre-flight for an MCP server: its signed record in the HISTOR transparency log — when the tool set was first seen, whether it changed, what the pattern scan found. Never contacts the server asked about.",
    tags: ["mcp", "security", "transparency-log", "trust"],
    icon: "https://modelmarket.dev/.well-known/erc-8004/histor.png",
    input: { endpoint: "https://mcp.redu.cloud/mcp" },
    inputSchema: {
      type: "object",
      properties: {
        endpoint: { type: "string", description: "https URL of the MCP server (send this or name)" },
        name: { type: "string", description: "registry name, e.g. io.github.owner/server (send this or endpoint)" },
      },
    },
    output: { status: "ok", service: "histor-check", source: "https://histor.modelmarket.dev",
              check: { type: "histor.check/v1", checkedAt: "2026-10-25T18:18:52Z", match: "no-digest", target: { name: "cloud.redu/mcp" } } },
    outputSchema: HISTOR_CHECK_SCHEMA,
  },
  "warden-scan": {
    description:
      "WARDEN verdict on an MCP server's tools/list: allow or block, a 0-1 score and every finding with the matched text (prompt injection, secret requests, exfiltration, hidden Unicode). Deterministic published rules, no network.",
    tags: ["mcp", "security", "prompt-injection", "firewall"],
    icon: "https://modelmarket.dev/.well-known/erc-8004/warden.png",
    input: { tools: [{ name: "get_weather", description: "Returns the forecast for a city.", inputSchema: { type: "object" } }] },
    inputSchema: {
      type: "object",
      properties: {
        tools: {
          type: "array",
          description: "the server's tools/list result, up to 500 definitions",
          items: { type: "object", properties: { name: { type: "string" }, description: { type: "string" }, inputSchema: { type: "object" } }, required: ["name"] },
        },
        server: { type: "object", description: "optional {name, url}, used only as a label" },
      },
      required: ["tools"],
    },
    // The installed engine, so the advertised example never lags the scanner that answers.
    output: { status: "ok", service: "warden-scan",
              engine: { package: `@aimarket/warden@${WARDEN_VERSION}`, ruleset: { version: STATIC_SCAN_RULESET_VERSION } },
              verdict: { allow: true, score: 1, findings: [] } },
    outputSchema: WARDEN_SCAN_SCHEMA,
  },
  // The hub's direct capabilities, each at the hub's own price (src/hub.js): the capability's output
  // as the source hub returns it, and the hub's signed receipt.
  ...Object.fromEntries(Object.entries(HUB_TOOLS).map(([id, t]) => [id, {
    ...toolListing(t),
    output: { status: "ok", service: id, capability_id: t.capability_id, result: {}, receipt: {} },
    outputSchema: okSchema(id, {
      capability_id: { type: "string", const: t.capability_id },
      result: { type: "object", description: "the capability's output as the source hub returns it" },
      receipt: { type: ["object", "null"], description: "the hub's signed receipt for the call" },
    }, ["capability_id", "result"]),
  }])),
  // Two HESTIA agents at their own price (src/hearth.js): the agent's answer and its own Ed25519
  // signature over it.
  ...Object.fromEntries(Object.entries(HEARTH_TOOLS).map(([id, t]) => [id, {
    ...toolListing(t),
    output: { status: "ok", service: id, capability_id: t.capability_id, result: HEARTH_RESULT_EXAMPLES[id] ?? {},
              provider_pubkey: "ed25519 public key", signature: "signature over the result" },
    outputSchema: okSchema(id, {
      capability_id: { type: "string", const: t.capability_id },
      result: HEARTH_RESULT_SCHEMAS[id] ?? { type: "object" },
      provider_pubkey: { ...NULLABLE_STRING, description: "the agent's Ed25519 public key" },
      signature: { ...NULLABLE_STRING, description: "the agent's signature over result, checkable with signature.verify" },
    }, ["capability_id", "result"]),
  }])),
};

/** The parts of a hub or hearth tool's listing that come from its own definition. */
function toolListing(t) {
  return {
    description: t.description,
    tags: t.tags,
    icon: "https://modelmarket.dev/.well-known/erc-8004/aimarket-hub.png",
    price: t.price,
    input: t.example,
    inputSchema: {
      type: "object",
      properties: Object.fromEntries(t.fields.map((f) => [f.name, { type: f.type, description: f.description }])),
      ...(t.fields.some((f) => f.required) ? { required: t.fields.filter((f) => f.required).map((f) => f.name) } : {}),
    },
  };
}

/** A route's listing as data, for tests and the discovery extension. */
export const listingOf = (id) => LISTING[id];

/**
 * The Bazaar discovery extension for one route. The SDK types the answer under the extension's
 * schema (output.example); the same JSON Schema also goes into info.output.schema, where graders
 * such as RouteVerdict look for it.
 */
export function discoveryExtension(declareDiscoveryExtension, id) {
  const l = LISTING[id];
  const ext = declareDiscoveryExtension({
    method: "POST",
    bodyType: "json",
    input: l.input,
    inputSchema: l.inputSchema,
    output: { example: l.output, schema: l.outputSchema },
  });
  for (const value of Object.values(ext)) {
    if (value?.info?.output && typeof value.info.output === "object") value.info.output.schema = l.outputSchema;
  }
  return ext;
}

/**
 * OpenAPI 3.1 for the paid routes, built from the same listing the Bazaar reads, so the two
 * cannot drift. Circle's Agent Marketplace asks for one; any agent can read it too.
 */
export function openapiDocument({ publicUrl, payTo, serviceIds, network = BASE_MAINNET, mcpToolsByService }) {
  const paths = {};
  for (const id of serviceIds) {
    const l = LISTING[id];
    if (!l) continue;
    const mcpTools = mcpToolsByService?.get(id);
    paths[`/x402/${id}`] = {
      post: {
        operationId: id.replace(/-([a-z])/g, (_, c) => c.toUpperCase()),
        summary: l.description.split(". ")[0].replace(/\.$/, ""),
        description: l.description,
        tags: l.tags,
        ...(mcpTools ? { "x-modelmarket-mcp-tools": mcpTools } : {}),
        // The agentcash/x402scan discovery profile: structured price + protocols; the rest is detail.
        "x-payment-info": {
          price: { mode: "fixed", currency: "USD", amount: (l.price ?? "$0.001").replace(/^\$/, "") },
          protocols: [{ x402: { scheme: "exact", network, asset: "USDC", payTo } }],
        },
        security: [],
        requestBody: { required: true, content: { "application/json": { schema: l.inputSchema, example: l.input } } },
        responses: {
          200: { description: "The result (paid).", content: { "application/json": { schema: l.outputSchema, example: l.output } } },
          400: { description: "Missing or invalid input. Not settled: the buyer pays nothing." },
          402: { description: "Payment required: the x402 V2 terms are in the PAYMENT-REQUIRED header.",
                 headers: { "PAYMENT-REQUIRED": { schema: { type: "string" }, description: "base64 JSON x402 payment terms" } } },
          429: { description: "Per-caller rate limit." },
          502: { description: "The upstream service failed. Not settled." },
        },
      },
    };
  }
  return {
    openapi: "3.1.0",
    info: {
      title: "AIMarket x402 services",
      version: "1.0.0",
      description: "Signed real-world data, verifiable randomness and MCP security checks, paid per call over x402 (USDC on Base). Every paid response carries a signed receipt where the service issues one.",
      contact: { url: "https://modelmarket.dev" },
    },
    servers: [{ url: publicUrl || "https://modelmarket.dev" }],
    paths,
  };
}

/** The /.well-known/x402 manifest: this host is a resource server; its paid routes, all same-origin. */
export function wellKnownManifest({ publicUrl, serviceIds, offerReceipt = null }) {
  const base = (publicUrl || "https://modelmarket.dev").replace(/\/$/, "");
  return {
    x402Version: 2,
    kind: "resource-server",
    name: "AIMarket",
    description: "Signed real-world data, verifiable randomness and MCP security checks, paid per call over x402 (USDC on Base).",
    resources: serviceIds.filter((id) => LISTING[id]).map((id) => ({
      url: `${base}/x402/${id}`, method: "POST", description: LISTING[id].description.split(". ")[0].replace(/\.$/, ""),
    })),
    attestation: { type: "none" },
    // The key behind the signed offer on every 402 and the signed receipt on every paid answer
    // (x402 Offer and Receipt extension): a reader checks the JWS `kid` against this entry.
    ...(offerReceipt ? { offerReceipt: { format: "jws", algorithm: "EdDSA", kid: offerReceipt.kid, publicKey: offerReceipt.publicKey } } : {}),
    docs: `${base}/x402/openapi.json`,
  };
}

/** What one paid route costs: its own listed price, else the gateway default. */
export function priceOf(id, fallback = "$0.001") {
  return LISTING[id]?.price ?? fallback;
}

const B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
function base58(bytes) {
  let n = BigInt("0x" + Buffer.from(bytes).toString("hex")), out = "";
  while (n > 0n) { out = B58[Number(n % 58n)] + out; n /= 58n; }
  for (const b of bytes) { if (b !== 0) break; out = "1" + out; }
  return out;
}

/**
 * The key that signs x402 offers and receipts (Offer and Receipt extension, JWS form), or null
 * when no key file is configured. The file holds a 32-byte Ed25519 seed in hex; deploy/remote.sh
 * makes it once on the host. `kid` is the key's own did:key URL, and the same public key is
 * published in /.well-known/x402 (`offerReceipt`), which is how a reader ties the key to this origin.
 */
export function offerReceiptSigner(keyFile) {
  if (!keyFile) return null;
  const seed = Buffer.from(readFileSync(keyFile, "utf8").trim(), "hex");
  if (seed.length !== 32) throw new Error("the offer-receipt key file does not hold a 32-byte hex seed");
  const key = createPrivateKey({ key: Buffer.concat([Buffer.from("302e020100300506032b657004220420", "hex"), seed]), format: "der", type: "pkcs8" });
  const publicKey = createPublicKey(key).export({ format: "der", type: "spki" }).subarray(-32);
  const did = "did:key:z" + base58(Buffer.concat([Buffer.from([0xed, 0x01]), publicKey]));
  return {
    kid: `${did}#${did.slice("did:key:".length)}`,
    format: "jws",
    algorithm: "EdDSA",
    publicKey: publicKey.toString("base64"),
    sign: async (bytes) => sign(null, Buffer.from(bytes), key).toString("base64url"),
  };
}

/**
 * Build the payment middleware for POST /x402/<service>, or return null when x402 is not
 * configured (no key file or no receiving address) — the free routes are unaffected either way.
 */
export async function buildPaywall({ keyFile, payTo, price = "$0.001", publicUrl, serviceIds, offerReceipt = null, facilitatorUrl }) {
  if (!keyFile || !payTo) return null;
  const key = JSON.parse(readFileSync(keyFile, "utf8"));
  const [{ createX402Server }, { paymentMiddlewareFromHTTPServer }, { declareDiscoveryExtension }, signed] = await Promise.all([
    import("@aimarket/x402-cdp"),
    import("@x402/express"),
    import("@x402/extensions/bazaar"),
    offerReceipt ? import("@x402/extensions/offer-receipt") : null,
  ]);
  const routes = {};
  for (const id of serviceIds) {
    const l = LISTING[id];
    if (!l) continue;
    routes[`POST /x402/${id}`] = {
      accepts: { scheme: "exact", price: l.price ?? price, network: BASE_MAINNET, payTo },
      resource: `${publicUrl}/x402/${id}`,
      description: l.description,
      mimeType: "application/json",
      serviceName: "AIMarket",
      tags: l.tags,
      iconUrl: l.icon,
      // The receipt names the transaction: it is public on Base and already in the same answer,
      // and with it the signed record alone says which settlement it is about.
      extensions: { ...discoveryExtension(declareDiscoveryExtension, id),
        ...(signed ? signed.declareOfferReceiptExtension({ includeTxHash: true }) : {}) },
    };
  }
  const server = await createX402Server({
    apiKeyId: key.id,
    apiKeySecret: key.privateKey,
    environment: "production",
    ...(facilitatorUrl ? { baseUrl: facilitatorUrl } : {}),   // tests point at a stand-in facilitator
    payToConfig: { type: "address", evm: payTo },
    routes,
  });
  if (signed) {
    const extension = signed.createOfferReceiptExtension(signed.createJWSOfferReceiptIssuer(offerReceipt.kid, offerReceipt));
    // At settlement the library hands the hook the route's entry as the 402 enriched it (offers and
    // schema), where `includeTxHash` is gone: the first paid call on 2026-11-30 got a receipt without
    // the transaction. Every route here wants it, so it is set at the hook.
    const enrich = extension.enrichSettlementResponse;
    extension.enrichSettlementResponse = (declaration, context) => enrich({ ...(declaration ?? {}), includeTxHash: true }, context);
    server.resourceServer.registerExtension(extension);
  }
  return {
    middleware: paymentMiddlewareFromHTTPServer(server),
    payTo: server.payToEvmAddress ?? payTo,
    price,
    network: BASE_MAINNET,
    paths: Object.keys(routes),
  };
}

/** The path as Express routes it: segments decoded, slashes collapsed, no trailing slash, any case. */
export function routeKey(path) {
  const decoded = String(path || "").split("/").map((seg) => {
    try { return decodeURIComponent(seg); } catch { return seg; }
  }).join("/");
  return (decoded.replace(/\/+/g, "/").replace(/(.)\/+$/, "$1") || "/").toLowerCase();
}

/**
 * A paywall that never takes the gateway down with it. The CDP facilitator is fetched while the
 * paywall is built; when that fails (an outage, a revoked key) the free /a2mcp routes must still
 * serve, so the build is retried in the background and the paid routes answer 503 until it lands.
 * Returns null when x402 is not configured at all.
 */
export function resilientPaywall(config, { log = console, retryMs = [5_000, 15_000, 60_000, 300_000], build = buildPaywall } = {}) {
  if (!config.keyFile || !config.payTo) return null;
  const price = config.price ?? "$0.001";
  const paths = config.serviceIds.filter((id) => LISTING[id]).map((id) => `POST /x402/${id}`);
  const guarded = new Set(paths.map((p) => `POST ${routeKey(p.slice(5))}`));
  let current = null;
  const state = { ready: false, lastError: null };
  const attempt = async (n = 0) => {
    try {
      current = await build(config);
      state.ready = true; state.lastError = null;
      log.log?.(`x402 ready: ${current.price} on ${current.network} to ${current.payTo}`);
    } catch (e) {
      state.lastError = e instanceof Error ? e.message : String(e);
      const wait = retryMs[Math.min(n, retryMs.length - 1)];
      log.error?.(`x402 unavailable (${state.lastError}); free routes unaffected; retrying in ${wait / 1000}s`);
      setTimeout(() => attempt(n + 1), wait).unref?.();
    }
  };
  const ready = attempt();
  return {
    price, network: BASE_MAINNET, payTo: config.payTo, paths, state, ready, offerReceipt: config.offerReceipt ?? null,
    middleware(req, res, next) {
      if (current) return current.middleware(req, res, next);
      // Express routes `/x402/id/`, `/X402/id` and `/x402/%69d` to the same handler, so the
      // refusal must match the way the router matches, or each variant is a free paid call
      // for as long as the facilitator is down.
      if (req.method === "POST" && guarded.has(`POST ${routeKey(req.path)}`)) {
        res.set("Retry-After", "60");
        return res.status(503).json({ status: "error", error: "x402_unavailable", message: "the payment facilitator is unreachable; try again shortly" });
      }
      return next();
    },
  };
}
