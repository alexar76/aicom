// The MCP Server Card of each door (SEP-2127, final since 2026-10-06), at the address the extension
// reserves: GET <streamable-http-url>/server-card. A card says where to connect and nothing about
// tools: the extension leaves them to tools/list. The names are the doors' names in the MCP Registry.
import { createHash } from "node:crypto";

export const CARD_TYPE = "application/mcp-server-card+json";
export const CARD_SCHEMA = "https://static.modelcontextprotocol.io/schemas/v1/server-card.schema.json";
const NAMESPACE = "dev.modelmarket";
const REPOSITORY = "https://github.com/alexar76/";

const SYMMARTYS = "Compliance and KYB checks: sanctions screening, EU VAT and EORI, company and LEI lookup. Free.";
/** By address: registry name, description (1 to 100 characters), public source where there is one. */
export const CARDS = {
  weather: { name: "weather", repository: "gaia",
             description: "Weather, air quality and nearest live sensors anywhere, each with a signed receipt. Free, no key." },
  symmartys: { name: "symmartys", repository: "symmartys", description: SYMMARTYS },
  // The former address of symmartys has a registry entry of its own, so its card names that address.
  emporion: { name: "emporion", repository: "symmartys", description: SYMMARTYS },
  domains: { name: "domains", repository: "domain-operator-kit",
             description: "Is a .com/.net/.org name free, and a signed one-year quote. Demo seller, orders refused. Free." },
  security: { name: "mcp-security",
              description: "Compare MCP tools and schema changes by date with HISTOR. Scan tool definitions with WARDEN. Free." },
  dev: { name: "coding-agents",
         description: "Before npm/pip install or connecting an MCP server: is the package real, which server fits. Free." },
  x402: { name: "x402-jobs",
          description: "Transcribe audio or video from a URL, or check a US carrier's FMCSA record. Paid in USDC on Base." },
  esim: { name: "esim",
          description: "Travel eSIM prices in 38 countries, two sellers side by side, with links to buy. Free, no key." },
};

export function serverCard(address, { origin, path, title, version, protocolVersions }) {
  const own = CARDS[address];
  const base = origin.replace(/\/+$/, "");
  return {
    $schema: CARD_SCHEMA,
    name: `${NAMESPACE}/${own.name}`,
    version,
    title: title.slice(0, 100),
    description: own.description,
    websiteUrl: `${base}${path}#${address === "emporion" ? "symmartys" : address}`,
    ...(own.repository ? { repository: { url: REPOSITORY + own.repository, source: "github" } } : {}),
    remotes: [{ type: "streamable-http", url: `${base}${path}/${address}`, supportedProtocolVersions: [...protocolVersions] }],
  };
}

// What the extension's discovery.md asks of a hosted card: any origin may read it, with its ETag.
const HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET",
  "Access-Control-Allow-Headers": "Content-Type, If-None-Match",
  "Access-Control-Expose-Headers": "ETag",
};

/** True when If-None-Match names this card (a list, weak tags and `*` included). */
function names(header, etag) {
  const tags = String(header ?? "").split(",").map((t) => t.trim().replace(/^W\//, ""));
  return tags.includes(etag) || tags.includes("*");
}

/** GET, HEAD and the CORS preflight of `/<address>/server-card` on the doors' router. */
export function mountCards(router, { available, ...about }) {
  for (const address of Object.keys(CARDS)) {
    const title = available(address);
    if (!title) continue;
    const body = Buffer.from(JSON.stringify(serverCard(address, { ...about, title })));
    const etag = `"${createHash("sha256").update(body).digest("hex")}"`;
    router.get(`/${address}/server-card`, (req, res) => {
      res.set({ ...HEADERS, "Cache-Control": "public, max-age=3600", ETag: etag });
      // Answered here, not by express: fetch() adds Cache-Control: no-cache to a request that carries
      // If-None-Match, and express then sends the whole body again.
      if (names(req.get("if-none-match"), etag)) return res.status(304).end();
      return res.set("Content-Type", CARD_TYPE).send(body); // a Buffer: the media type stays without a charset
    });
    router.options(`/${address}/server-card`, (_req, res) => res.status(204).set({ ...HEADERS, "Access-Control-Max-Age": "3600" }).end());
  }
}
