// Partner services an agent pays for itself. This gateway asks the provider for a quote and hands
// the agent the exact request to pay and replay; the payment goes from the agent's wallet to the
// provider. Nothing here signs, holds or forwards money, and no partner call is ever charged to the
// gateway.
import { failure, inputRequired, ok } from "./a2mcp.js";

// ── transcribe-quote ─────────────────────────────────────────────────────────────────────
// Speech is Cheap transcribes prerecorded audio and video at a public URL, paid per job over x402
// v2 in USDC on Base (https://docs.speechischeap.com/x402-v2.md): POST the job, get 402 with the
// price and a purchase_id in the resource URL, pay, replay until a job id comes back, then GET the
// job for free. In a pilot with them a purchase counts as ours when its initial unsigned quote
// request carries X-ModelMarket-Pilot: 1; the quote below is that request. First window: 2026-12-09
// to 2026-12-23 UTC, 68 tagged quotes and no purchase, 66 of the 67 we could match sent by directories'
// and rating services' robots. Second window: SIC_PILOT_FROM to SIC_PILOT_UNTIL. The provider asked
// (Ilya, 2026-12-24) for the header on real user traffic only, so it is sent only when the caller of
// handle() says so (ctx.userTraffic, set by the MCP door), never by default.

export const SIC_ENDPOINT = "https://api.speechischeap.com/v2/x402/jobs/";
export const SIC_JOB_URL = "https://api.speechischeap.com/v2/jobs/";
export const SIC_DOCS = "https://docs.speechischeap.com/x402-v2.md";
export const SIC_PILOT_HEADER = "X-ModelMarket-Pilot";
export const SIC_PILOT_FROM = Date.parse("2027-01-05T00:00:00Z");
export const SIC_PILOT_UNTIL = Date.parse("2027-01-19T00:00:00Z");
const BASE = "eip155:8453";
const USDC_BASE = "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913";
const LANGUAGE_RE = /^[a-z]{2,3}(?:-[a-z0-9]{2,8})?$/;
const PROVIDER_TEXT = 300;

/** The x402 v2 quote of a 402 answer: the PAYMENT-REQUIRED header (base64 JSON) or, failing that, the body. */
export function quoteOf(headerValue, body) {
  if (headerValue) {
    try { return JSON.parse(Buffer.from(String(headerValue), "base64").toString("utf8")); } catch { /* the body below */ }
  }
  return body && typeof body === "object" ? body : null;
}

/** A public http(s) URL without credentials, or null. Only its form is checked: this gateway never fetches it. */
function mediaUrl(value) {
  if (typeof value !== "string" || !value.trim() || value.length > 2048) return null;
  let u;
  try { u = new URL(value.trim()); } catch { return null; }
  if ((u.protocol !== "https:" && u.protocol !== "http:") || u.username || u.password) return null;
  return u.toString();
}

export function transcribeQuote({ fetchImpl, timeoutMs = 12_000, now = () => Date.now() }) {
  const service = {
    id: "transcribe-quote",
    methods: ["POST"],
    fields: [
      { name: "input_url", type: "string", required: true,
        description: "public http(s) URL of the audio or video file, without credentials, e.g. https://example.com/talk.mp3" },
      { name: "input_duration", type: "number", required: true,
        description: "the file's length in seconds, 6 to 86400; it sets the price, and a longer file fails with a full refund" },
      { name: "language", type: "string", required: false,
        description: "lowercase language code such as en or de; leave out to detect it per segment" },
    ],
  };
  service.handle = async (params, ctx = {}) => {
    if (params.input_url === undefined && params.input_duration === undefined) {
      return [200, inputRequired(service, "send input_url (a public URL of the file) and input_duration (its length in seconds)")];
    }
    const url = mediaUrl(params.input_url);
    if (!url) return [400, failure(service, "bad_input_url", "input_url must be a public http(s) URL of the file, without a user name or password")];
    const seconds = Number(params.input_duration);
    if (!Number.isFinite(seconds) || seconds < 6 || seconds > 86_400) {
      return [400, failure(service, "bad_input_duration", "input_duration is the file's length in seconds, 6 to 86400 (ffprobe prints it)")];
    }
    const language = params.language === undefined || params.language === "" ? null : String(params.language).trim().toLowerCase();
    if (language !== null && (language.length > 16 || !LANGUAGE_RE.test(language))) {
      return [400, failure(service, "bad_language", "language is a lowercase code such as en, or leave it out")];
    }
    const body = { input_url: url, input_duration: seconds, ...(language ? { language } : {}) };
    const pilot = ctx.userTraffic === true && now() >= SIC_PILOT_FROM && now() < SIC_PILOT_UNTIL;
    const headers = { "content-type": "application/json", "user-agent": "okx-a2mcp/0.1 (+https://modelmarket.dev)",
                      ...(pilot ? { [SIC_PILOT_HEADER]: "1" } : {}) };
    let res;
    try {
      res = await fetchImpl(SIC_ENDPOINT, { method: "POST", headers, body: JSON.stringify(body), signal: AbortSignal.timeout(timeoutMs) });
    } catch {
      return [502, failure(service, "upstream_unreachable", "Speech is Cheap did not answer; try again")];
    }
    let answer = null;
    try { answer = await res.json(); } catch { /* no body */ }
    if (res.status !== 402) {
      const said = typeof answer?.error === "string" ? answer.error.slice(0, PROVIDER_TEXT) : "";
      if (res.status >= 400 && res.status < 500) {
        return [400, failure(service, "provider_refused_input", `Speech is Cheap refused the job${said ? `: ${said}` : ""}`)];
      }
      return [502, failure(service, "upstream_error", `Speech is Cheap answered ${res.status} instead of a quote`)];
    }
    const quote = quoteOf(res.headers.get("payment-required"), answer);
    const offer = Array.isArray(quote?.accepts)
      ? quote.accepts.find((a) => a?.network === BASE && String(a?.asset || "").toLowerCase() === USDC_BASE) : null;
    const resource = typeof quote?.resource?.url === "string" ? quote.resource.url : "";
    const amount = /^\d{1,12}$/.test(String(offer?.amount ?? "")) ? String(offer.amount) : "";
    if (!offer || !amount || !resource.startsWith(SIC_ENDPOINT) || typeof offer.payTo !== "string") {
      return [502, failure(service, "upstream_error", "Speech is Cheap's quote was not a USDC-on-Base x402 v2 offer")];
    }
    const validFor = Number.isInteger(offer.maxTimeoutSeconds) ? offer.maxTimeoutSeconds : 300;
    const sendHeaders = { "content-type": "application/json", ...(pilot ? { [SIC_PILOT_HEADER]: "1" } : {}) };
    return [200, ok(service, {
      provider: "Speech is Cheap",
      job: "transcription of a prerecorded audio or video file at a public URL",
      price: {
        usd: Number(amount) / 1e6, amount_atomic: amount, asset: "USDC", network: `${BASE} (Base)`, pay_to: offer.payTo,
        quoted_at: new Date(now()).toISOString(), valid_for_seconds: validFor,
        rate: "the provider's pay-as-you-go rate: $0.002 per audio minute, $0.01 at least",
      },
      pay_and_run: {
        method: "POST", url: resource, headers: sendHeaders, body,
        steps: [
          `Pay this quote within ${validFor} s from your own wallet with an x402 v2 client (exact scheme, USDC on Base): send the same body to url with the proof in a PAYMENT-SIGNATURE header. An expired quote: call this tool again.`,
          "The first paid answer is usually 202 without a job id while the payment confirms: send the same request and proof again until it has an id. A replay never charges twice.",
          `Read the transcript for free: GET ${SIC_JOB_URL}<id> until its status is COMPLETED.`,
        ],
      },
      payment: "goes from your wallet to Speech is Cheap; ModelMarket takes no payment and holds no funds",
      refunds: "the provider refunds failed jobs and unused time to the paying wallet",
      docs: SIC_DOCS,
      ...(pilot ? { attribution: `This quote carries ${SIC_PILOT_HEADER}: 1, ModelMarket's pilot tag with Speech is Cheap until 2027-01-19 UTC. Keep the header on the paid request.` } : {}),
    })];
  };
  return service;
}

// ── carrier-check-quote ──────────────────────────────────────────────────────────────────
// Ni Biashara sells a live FMCSA record for a US motor carrier (legal name, operating status, authority,
// safety rating, fleet, crashes and inspections, risk flags) per call over x402 v2 in USDC on Base: GET the
// shelf URL with dot or mc, get 402 with the price, pay, replay the same GET. ModelMarket and Ni Biashara
// run a two-week pilot (Craig, 2026-12-20; from the paid test of 2026-12-24) on a SKU that exists only for it, carrier-authority-check-03 at
// $0.03; Ni Biashara counts the settled calls on that SKU. Until NB_PILOT_UNTIL the quote below asks that
// SKU and carries X-ModelMarket-Pilot: 1; after it, their standard SKU (listed at $0.02) without the tag.

export const NB_HOST = "https://agents.nibiashara.biz";
export const NB_PILOT_SKU = "carrier-authority-check-03";
export const NB_STANDARD_SKU = "carrier-authority-check";
export const NB_CATALOG = `${NB_HOST}/catalog`;
export const NB_PILOT_UNTIL = Date.parse("2027-01-07T00:00:00Z");
const DOT_RE = /^\d{1,8}$/;
const MC_RE = /^\d{1,7}$/;

/** A USDOT or MC/docket number: digits only, with an optional prefix (USDOT 44110, MC-123456). */
function carrierNumber(value, prefix) {
  if (value === undefined || value === null || value === "") return null;
  const s = String(value).trim().toUpperCase().replace(prefix, "").replace(/[\s#:-]/g, "");
  return s;
}

export function carrierCheckQuote({ fetchImpl, timeoutMs = 12_000, now = () => Date.now() }) {
  const service = {
    id: "carrier-check-quote",
    methods: ["POST"],
    fields: [
      { name: "dot", type: "string", required: false, description: "the carrier's USDOT number, e.g. 44110 (this or mc)" },
      { name: "mc", type: "string", required: false, description: "the carrier's MC/docket number, e.g. 123456 (this or dot)" },
    ],
  };
  service.handle = async (params) => {
    const dot = carrierNumber(params.dot, /^US\s*DOT/);
    const mc = carrierNumber(params.mc, /^MC/);
    if (dot === null && mc === null) {
      return [200, inputRequired(service, "send dot (the carrier's USDOT number) or mc (its MC/docket number)")];
    }
    if (dot !== null && !DOT_RE.test(dot)) return [400, failure(service, "bad_dot", "dot is a USDOT number: digits only, up to 8")];
    if (mc !== null && !MC_RE.test(mc)) return [400, failure(service, "bad_mc", "mc is an MC/docket number: digits only, up to 7")];
    const pilot = now() < NB_PILOT_UNTIL;
    const sku = pilot ? NB_PILOT_SKU : NB_STANDARD_SKU;
    const shelf = `${NB_HOST}/shelf/${sku}`;
    const url = `${shelf}?${dot !== null ? `dot=${dot}` : `mc=${mc}`}`;
    const tag = pilot ? { [SIC_PILOT_HEADER]: "1" } : {};
    let res;
    try {
      res = await fetchImpl(url, { method: "GET", headers: { accept: "application/json", "user-agent": "okx-a2mcp/0.1 (+https://modelmarket.dev)", ...tag },
                                   signal: AbortSignal.timeout(timeoutMs) });
    } catch {
      return [502, failure(service, "upstream_unreachable", "Ni Biashara did not answer; try again")];
    }
    let answer = null;
    try { answer = await res.json(); } catch { /* no body */ }
    if (res.status !== 402) {
      const said = typeof answer?.error === "string" ? answer.error.slice(0, PROVIDER_TEXT) : "";
      if (res.status >= 400 && res.status < 500) {
        return [400, failure(service, "provider_refused_input", `Ni Biashara refused the lookup${said ? `: ${said}` : ""}`)];
      }
      return [502, failure(service, "upstream_error", `Ni Biashara answered ${res.status} instead of a quote`)];
    }
    const quote = quoteOf(res.headers.get("payment-required"), answer);
    const offer = Array.isArray(quote?.accepts)
      ? quote.accepts.find((a) => a?.network === BASE && String(a?.asset || "").toLowerCase() === USDC_BASE) : null;
    const amount = /^\d{1,12}$/.test(String(offer?.amount ?? "")) ? String(offer.amount) : "";
    const resource = typeof quote?.resource?.url === "string" ? quote.resource.url.split("?")[0] : "";
    if (!offer || !amount || resource !== shelf || typeof offer.payTo !== "string") {
      return [502, failure(service, "upstream_error", "Ni Biashara's quote was not a USDC-on-Base x402 v2 offer for this lookup")];
    }
    const validFor = Number.isInteger(offer.maxTimeoutSeconds) ? offer.maxTimeoutSeconds : 300;
    return [200, ok(service, {
      provider: "Ni Biashara",
      job: "live FMCSA record of a US motor carrier: legal name, operating status, authority, safety rating, fleet size, crash and inspection summary, risk flags",
      carrier: dot !== null ? { dot } : { mc },
      price: {
        usd: Number(amount) / 1e6, amount_atomic: amount, asset: "USDC", network: `${BASE} (Base)`, pay_to: offer.payTo,
        quoted_at: new Date(now()).toISOString(), valid_for_seconds: validFor, sku,
      },
      pay_and_run: {
        method: "GET", url, headers: { accept: "application/json", ...tag },
        steps: [
          `Pay this quote within ${validFor} s from your own wallet with an x402 v2 client (exact scheme, USDC on Base): send the same GET to url with the proof in a PAYMENT-SIGNATURE header. An expired quote: call this tool again.`,
          "The paid answer is the carrier's record as JSON. Check legal_name and the authority against the FMCSA SAFER page before you rely on it.",
        ],
      },
      payment: "goes from your wallet to Ni Biashara; ModelMarket takes no payment and holds no funds",
      catalog: NB_CATALOG,
      ...(pilot ? { attribution: `This quote is for ${NB_PILOT_SKU}, the SKU of ModelMarket's pilot with Ni Biashara until 2027-01-07 UTC; Ni Biashara counts the paid calls on it.` } : {}),
    })];
  };
  return service;
}

export function partnerServices(opts) {
  return [transcribeQuote(opts), carrierCheckQuote(opts)];
}
