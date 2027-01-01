import { argumentFilters, filterKeys, operations, schemaTypes } from "./historyFilters.js";
import { createHmac } from "node:crypto";
import { readFileSync } from "node:fs";
import {
  StaticScanGate, ThreatFeed, ThreatGate, Warden, STATIC_SCAN_RULESET_VERSION,
} from "@aimarket/warden";
import { failure, inputRequired, ok } from "./a2mcp.js";
import { SNAPSHOT, shareBelow, toolListCost } from "./toolcost.js";

// The package does not export ./package.json, so read it next to the entry point it resolves to.
const WARDEN_VERSION = JSON.parse(
  readFileSync(new URL("../package.json", import.meta.resolve("@aimarket/warden")), "utf8"),
).version;

const MAX_TOOLS = 500;
const MAX_TEXT = 20_000;          // description or title of one tool definition; longer is refused
const MAX_NAME = 256;
const MAX_SERVER_NAME = 200;
const MAX_SERVER_URL = 2048;
const NAME_RE = /^[A-Za-z0-9][A-Za-z0-9._\-/]{0,199}$/;
const PACKAGE_RE = /^(npm|pypi):[@A-Za-z0-9][A-Za-z0-9._~\-/]{0,213}$/i;

// ── histor-check ────────────────────────────────────────────────────────────────────────
// A pre-flight for an MCP server the caller is about to connect to: HISTOR's signed record of
// its tool set — when it was first pinned, whether it changed, what the pattern scan found.
// HISTOR answers only from its own observations; it never fetches the URL it is asked about,
// so this service sends nothing to the address a caller supplies.

const HISTOR_ATTEMPTS = 2;

function historCheck({ historUrl, fetchImpl, timeoutMs, freePerMinute = 200, now = () => Date.now() }) {
  // HISTOR caps a routing hub at 300 checks a minute from one address, free and paid alike. Free
  // calls get a shared budget below that, so a crowd of free callers cannot starve the paid route.
  let freeWindow = { start: 0, count: 0 };
  const freeAllowed = () => {
    const t = now();
    if (t - freeWindow.start >= 60_000) freeWindow = { start: t, count: 0 };
    if (freeWindow.count >= freePerMinute) return false;
    freeWindow.count++;
    return true;
  };
  const service = {
    id: "histor-check",
    methods: ["POST", "GET"],
    fields: [
      { name: "endpoint", type: "string", required: false,
        description: "https URL of the MCP server, e.g. https://mcp.example.com/mcp (send this or name)" },
      { name: "name", type: "string", required: false,
        description: "registry name of the server, e.g. io.github.owner/server (send this or endpoint)" },
      { name: "package", type: "string", required: false,
        description: "or its package: npm:<name> or pypi:<name>" },
    ],
  };
  service.handle = async (params, ctx) => {
    const endpoint = typeof params.endpoint === "string" ? params.endpoint.trim() : "";
    const name = typeof params.name === "string" ? params.name.trim() : "";
    const pkg = typeof params.package === "string" ? params.package.trim() : "";
    const dated = ctx.web && !ctx.paid && (ctx.dated || ["since", "until", ...filterKeys].some(key => key in params));
    if (dated) {
      const keys = ["endpoint", "name", "package", "targetId"].filter(key => key in params);
      const value = params[keys[0]];
      if (keys.length !== 1 || typeof value !== "string" || !value || /[\s\\?#\x00-\x1f\x7f\uD800-\uDFFF]/u.test(value)
          || value.length > (endpoint ? 2000 : 500) || (keys[0] === "targetId" && !/^[0-9a-f]{16}$/.test(value))
          || (ctx.dated && Object.keys(params).some(k => ![...keys, "since", "until", ...filterKeys].includes(k)))) {
        return [400, failure(service, "bad_target", "Give exactly one endpoint, registry name, package or targetId")];
      }
    }
    if (!dated && !endpoint && !name && !pkg) return [200, inputRequired(service, "send endpoint, name or package")];
    let query;
    // npm:<package> and pypi:<package> name a server too; under `name` they used to be refused as
    // "not a registry name" (seen live 2026-12-03 with npm:@playwright/mcp).
    const asPackage = pkg || (PACKAGE_RE.test(name) ? name : "");
    if (dated && params.targetId) {
      query = { targetId: params.targetId };
    } else if (dated && name && !asPackage) {
      query = { name };
    } else if (asPackage && !endpoint) {
      if (!PACKAGE_RE.test(asPackage)) return [400, failure(service, "bad_package", "package must be npm:<name> or pypi:<name>")];
      query = { package: asPackage.replace(/^(npm|pypi):/i, (m) => m.toLowerCase()) };
    } else if (endpoint) {
      let url;
      try { url = new URL(endpoint); } catch { url = null; }
      if (!url || url.protocol !== "https:" || endpoint.length > 2048) {
        return [400, failure(service, "bad_endpoint", "endpoint must be an https URL of at most 2048 characters")];
      }
      query = { endpoint: dated ? endpoint : url.href };
    } else {
      if (!NAME_RE.test(name)) return [400, failure(service, "bad_name", "name must be a registry name like io.github.owner/server")];
      query = { name };
    }
    if (dated) {
      const { since, until } = params;
      const isDay = (day) => typeof day === "string" && /^\d{4}-\d{2}-\d{2}$/.test(day)
        && Number.isFinite(Date.parse(day)) && new Date(day).toISOString().startsWith(day);
      if (!isDay(since) || since.startsWith("0000") || (until !== undefined && (!isDay(until) || until < since))
          || (until || since) > new Date(now()).toISOString().slice(0, 10)) {
        return [400, failure(service, "bad_dates", "Use YYYY-MM-DD in UTC, since through until, up to today")];
      }
      if (endpoint && (!/^https:\/\/[^/]+/i.test(endpoint) || new URL(endpoint).username || new URL(endpoint).password || /^https:\/\/[^/]*@/i.test(endpoint))) {
        return [400, failure(service, "bad_target", "Give one server without credentials, query or fragment")];
      }
      const { tool, field } = params;
      if (("tool" in params && (typeof tool !== "string" || !tool.trim() || Array.from(tool).length > 256
          || /[\x00-\x1f\x7f\uD800-\uDFFF]/u.test(tool)))
          || ("field" in params && (!tool || !["inputSchema", "outputSchema", "description"].includes(field)))) {
        return [400, failure(service, "bad_filter", "Use an exact tool name and optionally inputSchema, outputSchema or description")];
      }
      if (tool) query.tool = tool;
      if (field) query.field = field;
      if (Object.keys(argumentFilters).some(k => k in params)) {
        const { argument, operation, fromType, toType } = params;
        if (!tool || (field && field !== "inputSchema") || typeof argument !== "string" || !argument.trim()
            || Array.from(argument).length > 256 || /[\x00-\x1f\x7f\uD800-\uDFFF]/u.test(argument)
            || ("operation" in params && !operations.includes(operation))
            || ("fromType" in params && !schemaTypes.includes(fromType))
            || ("toType" in params && !schemaTypes.includes(toType))
            || (("fromType" in params || "toType" in params) && (operation !== "type-changed" || fromType === toType))) {
          return [400, failure(service, "bad_filter", "Use an input argument with a tool and an optional operation. Type filters require type-changed.")];
        }
        query.field = "inputSchema";
        for (const k of Object.keys(argumentFilters)) if (k in params) query[k] = params[k];
      }
      query.since = since;
      if (until) query.until = until;
    }
    if (!ctx.paid && !freeAllowed()) {
      return [429, failure(service, "free_capacity", "free checks are at capacity this minute; retry shortly, or use the paid x402 route")];
    }
    // HISTOR's host loses packets at times (2026-10-25: 4-7 of 25 TCP connects from our other hosts
    // waited on a resent SYN). A lost connection is retried once before the caller is told HISTOR is
    // unreachable; an answer HISTOR did give, whatever its status, is never retried. A check is read-only,
    // so asking twice cannot change anything.
    let res;
    for (let attempt = 1; attempt <= HISTOR_ATTEMPTS && !res; attempt++) {
      try {
        res = await fetchImpl(`${historUrl}/api/v1/${dated ? "changes-by-date" : "check"}`, {
          method: "POST",
          headers: {
            "content-type": "application/json",
            "user-agent": "okx-a2mcp/0.1 (+https://modelmarket.dev)",
            // HISTOR gives a routing hub ten per-caller buckets under one address, keyed on an
            // opaque buyer id: an HMAC of the caller's address under a secret HISTOR never sees.
            "x-aimarket-routing-hub": "okx-a2mcp",
            "x-aimarket-buyer": ctx.callerId,
          },
          body: JSON.stringify(query),
          signal: AbortSignal.timeout(timeoutMs),
        });
      } catch {
        res = null;
      }
    }
    if (!res) return [502, failure(service, "upstream_unreachable", "HISTOR did not answer; try again")];
    if (res.status === 429) return [429, failure(service, "rate_limited", "too many checks; slow down")];
    let body;
    try { body = await res.json(); } catch { body = null; }
    if (dated && res.status === 400) return [400, failure(service, "bad_history_query", "Check the server and UTC dates")];
    if (!res.ok || !body || typeof body !== "object") {
      return [502, failure(service, "upstream_error", `HISTOR answered ${res.status}`)];
    }
    if (dated) {
      if (body.type !== "histor.changes-by-date/v1" || !["changed", "unchanged", "unknown"].includes(body.verdict)
          || !["none", "partial", "complete"].includes(body.coverage)
          || filterKeys.some(k => body.filter?.[k] !== query[k])
          || !body.window || !Array.isArray(body.changes) || !Array.isArray(body.reasons)) {
        return [502, failure(service, "upstream_error", "Invalid HISTOR history response")];
      }
      return [200, ok(service, { source: historUrl, history: body })];
    }
    return [200, ok(service, { source: historUrl, check: body })];
  };
  return service;
}

// ── warden-scan ─────────────────────────────────────────────────────────────────────────
// The caller sends a server's tools/list; WARDEN's static rule table and its built-in threat
// deny-list decide whether a host should expose those definitions to a model. Pure function of
// the input: no network, no state. Origin and pinning are host state and are not run here.

const POLICY = Object.freeze({
  blockAtSeverity: "high",
  sensitiveToolPatterns: [],
  allowUnknownServers: true,
  pinToolDefs: false,
});

/**
 * Check one advertised tool definition and hand it to WARDEN whole. Nothing is cut or dropped:
 * a description cut at a limit hides whatever an attacker put after it (it returned allow:true
 * for a poisoned tool padded past the cut), and dropping members such as `_meta` or `icons`
 * hides the surfaces WARDEN scans since ruleset v6. Too long is refused, not shortened.
 */
function checkTool(t, i) {
  if (!t || typeof t !== "object" || Array.isArray(t)) return `tools[${i}] must be an object`;
  if (typeof t.name !== "string" || !t.name.trim()) return `tools[${i}] needs a non-empty string name`;
  if (t.name.length > MAX_NAME) return `tools[${i}].name exceeds ${MAX_NAME} characters`;
  for (const k of ["description", "title"]) {
    if (t[k] !== undefined && typeof t[k] !== "string") return `tools[${i}].${k} must be a string`;
    if (typeof t[k] === "string" && t[k].length > MAX_TEXT) {
      return `tools[${i}].${k} exceeds ${MAX_TEXT} characters; refused rather than cut, since a cut would hide what follows`;
    }
  }
  for (const k of ["inputSchema", "outputSchema", "annotations"]) {
    if (t[k] !== undefined && (!t[k] || typeof t[k] !== "object" || Array.isArray(t[k]))) return `tools[${i}].${k} must be an object`;
  }
  return null;
}

// WARDEN quotes the scanned text back: the matched span and, since 0.27.0, the clause around it
// (`… signature (<rule>) at "<span>" in "<clause>".`, or `… <rule note> — at "<span>" …`), and the
// threat feed names its matched pattern (`… (matched "<pattern>" in the tool definition, …)`). This
// gateway's answers are read by crawlers and models, and a quoted instruction is still an
// instruction, so a finding keeps only what precedes the first such marker: the tool name, the
// field and the rule. Cutting at the FIRST marker is what makes it safe: the span and clause come
// after the real marker, and a marker an attacker plants earlier (in a tool or parameter name) only
// cuts more. The quoted text is not escaped for '"', so parsing from the end could be steered.
const EVIDENCE_MARKERS = [[') at "', 1], [' \u2014 at "', 0], [' (matched "', 0]];

export function withoutEvidence(message) {
  const text = String(message ?? "");
  let cut = -1;
  for (const [marker, keep] of EVIDENCE_MARKERS) {
    const i = text.indexOf(marker);
    if (i !== -1 && (cut === -1 || i + keep < cut)) cut = i + keep;
  }
  if (cut === -1) return text;
  const head = text.slice(0, cut).trimEnd();
  return head.endsWith(".") ? head : `${head}.`;
}

function wardenScan() {
  const warden = new Warden({ gates: [new StaticScanGate(), new ThreatGate(new ThreatFeed({}))], policy: POLICY });
  const service = {
    id: "warden-scan",
    methods: ["POST"],
    fields: [
      { name: "tools", type: "array", required: true,
        description: `the server's tools/list result: [{name, description, inputSchema, ...}], at most ${MAX_TOOLS}` },
      { name: "server", type: "object", required: false,
        description: "optional {name, url} of the server, used only to label the verdict" },
    ],
  };
  service.handle = async (params) => {
    const raw = Array.isArray(params.tools) ? params.tools : Array.isArray(params.tools?.tools) ? params.tools.tools : null;
    if (!raw || raw.length === 0) return [200, inputRequired(service, "send tools: the server's tools/list result")];
    if (raw.length > MAX_TOOLS) return [400, failure(service, "too_many_tools", `at most ${MAX_TOOLS} tools per scan`)];
    for (let i = 0; i < raw.length; i++) {
      const problem = checkTool(raw[i], i);
      if (problem) return [400, failure(service, "bad_tool", problem)];
    }
    const tools = raw.map((t) => ({ ...t, description: t.description ?? "", inputSchema: t.inputSchema ?? {} }));
    const s = params.server && typeof params.server === "object" ? params.server : {};
    if ((typeof s.name === "string" && s.name.length > MAX_SERVER_NAME) ||
        (typeof s.url === "string" && s.url.length > MAX_SERVER_URL)) {
      return [400, failure(service, "bad_server", `server.name must be at most ${MAX_SERVER_NAME} characters and server.url at most ${MAX_SERVER_URL}; refused rather than cut before the threat-list check`)];
    }
    const label = typeof s.name === "string" && s.name.trim() ? s.name.trim() : "submitted";
    const server = { id: label, name: label, transport: "http",
                     ...(typeof s.url === "string" ? { url: s.url } : {}) };
    const v = await warden.vet(server, tools);
    return [200, ok(service, {
      engine: { package: `@aimarket/warden@${WARDEN_VERSION}`, ruleset: v.rulesets.staticScan },
      verdict: {
        allow: v.allow,
        score: v.score,
        decidedBy: v.decidedBy ?? null,
        blockedTools: v.blockedTools,
        allowedTools: v.allowedTools,
        findings: v.findings.map((f) => ({
          gate: f.gate, code: f.code, severity: f.severity, tool: f.tool ?? null,
          advisory: Boolean(f.advisory), message: withoutEvidence(f.message),
        })),
      },
      scope: "tool definitions only: static rules + built-in threat list; origin and pinning are host state and not checked",
    })];
  };
  return service;
}

// ── check-server ────────────────────────────────────────────────────────────────────
// One question for a caller who has only an address: what is known about this MCP server? Of the
// calls to the four tools of the free MCP server for security, 17 answered and 185 failed in six
// weeks (2026-10-20 to 2026-12-03): they want a tools array, or the server under one exact field
// name. This takes whatever names the server (an https URL, a host, npm:<package>,
// pypi:<package>, a registry name), asks HISTOR in the forms that could match, and puts the
// record in one answer: tools and their token cost, how long the set has stood and how often it
// moved, what the pattern scan matched. HISTOR answers from its own reads; nothing is sent to the
// address the caller names. "Not recorded" is an answer, with what to do next, not an error.

const CHECK_SERVER_ASKS = 3;   // forms of one reference tried at HISTOR, at most

/** The forms `raw` could name a server in, the likeliest first: [{endpoint} | {name} | {package}]. */
export function serverForms(raw) {
  const text = String(raw ?? "").trim();
  if (!text || text.length > 2048 || /\s/.test(text)) return { problem: "send server: an https URL, npm:<package>, pypi:<package> or a registry name" };
  if (PACKAGE_RE.test(text)) return { forms: [{ package: text.replace(/^(npm|pypi):/i, (m) => m.toLowerCase()) }] };
  if (/^http:\/\//i.test(text)) return { problem: "HISTOR reads https servers only: send the https address" };
  if (/^[a-z][a-z0-9+.-]*:\/\//i.test(text) && !/^https:\/\//i.test(text)) return { problem: "send an https URL, npm:<package>, pypi:<package> or a registry name" };
  const forms = [];
  const asUrl = (value) => {
    let url;
    try { url = new URL(value); } catch { return; }
    if (url.protocol !== "https:" || !url.hostname.includes(".")) return;
    forms.push({ endpoint: url.href });
    // A bare host is most often a server that lives at /mcp.
    if (url.pathname === "/" && !url.search) forms.push({ endpoint: `${url.origin}/mcp` });
  };
  if (/^https:\/\//i.test(text)) asUrl(text);
  else {
    // io.github.owner/server is a registry name, mcp.example.com/mcp is a host with a path, and
    // both have the same shape: ask for the name first, then for the address.
    // A registry name always has a namespace and a slash; a bare word names nothing.
    if (NAME_RE.test(text) && text.includes("/")) forms.push({ name: text });
    asUrl(`https://${text}`);
  }
  if (!forms.length) return { problem: "send server: an https URL, npm:<package>, pypi:<package> or a registry name" };
  return { forms: forms.slice(0, CHECK_SERVER_ASKS) };
}

const day = (stamp) => (typeof stamp === "string" ? stamp.slice(0, 10) : null);

function checkServer({ historUrl, fetchImpl, timeoutMs, freeServerPerMinute = 20, now = () => Date.now() }) {
  let freeWindow = { start: 0, count: 0 };
  const freeAllowed = () => {
    const t = now();
    if (t - freeWindow.start >= 60_000) freeWindow = { start: t, count: 0 };
    if (freeWindow.count >= freeServerPerMinute) return false;
    freeWindow.count++;
    return true;
  };
  const service = {
    id: "check-server",
    methods: ["POST", "GET"],
    fields: [
      { name: "server", type: "string", required: true,
        description: "the MCP server: its https URL, npm:<package>, pypi:<package>, or its registry name such as io.github.owner/server" },
    ],
  };
  const ask = async (path, init, ctx) => {
    // As histor-check: one retry of a connection that was lost, never of an answer.
    for (let attempt = 1; attempt <= HISTOR_ATTEMPTS; attempt++) {
      try {
        return await fetchImpl(`${historUrl}${path}`, {
          ...init,
          headers: { "content-type": "application/json", "user-agent": "okx-a2mcp/0.1 (+https://modelmarket.dev)",
                     "x-aimarket-routing-hub": "okx-a2mcp", "x-aimarket-buyer": ctx.callerId },
          signal: AbortSignal.timeout(timeoutMs),
        });
      } catch { /* retried below */ }
    }
    return null;
  };
  service.handle = async (params, ctx) => {
    const raw = ["server", "endpoint", "url", "name", "package"].map((k) => params[k]).find((v) => typeof v === "string" && v.trim());
    if (!raw) return [200, inputRequired(service, "send server: an https URL, npm:<package>, pypi:<package> or a registry name")];
    const { forms, problem } = serverForms(raw);
    if (problem) return [400, failure(service, "bad_server", problem)];
    if (!ctx.paid && !freeAllowed()) {
      return [429, failure(service, "free_capacity", "free checks are at capacity this minute; retry shortly")];
    }
    let check = null;
    const tried = [];
    for (const form of forms) {
      const res = await ask("/api/v1/check", { method: "POST", body: JSON.stringify(form) }, ctx);
      if (!res) return [502, failure(service, "upstream_unreachable", "HISTOR did not answer; try again")];
      if (res.status === 429) return [429, failure(service, "rate_limited", "too many checks; slow down")];
      let body;
      try { body = await res.json(); } catch { body = null; }
      if (!res.ok || !body || typeof body !== "object") return [502, failure(service, "upstream_error", `HISTOR answered ${res.status}`)];
      tried.push(form);
      check = body;
      if (body.target?.id) break;
    }
    const verify = { issuer: check.issuer ?? null, checkedAt: check.checkedAt ?? null, logTreeSize: check.log?.treeSize ?? null,
                     how: `POST ${historUrl}/api/v1/check with the same reference returns these facts signed by HISTOR` };
    if (!check.target?.id) {
      return [200, ok(service, {
        recorded: false,
        summary: "HISTOR has no record of this server.",
        asked: tried,
        next: "It is not in the registries HISTOR reads, or is listed under another address. Send its tools/list to warden_scan for a static scan and to tool_list_cost for its token cost.",
        verify,
      })];
    }
    const target = check.target;
    const seen = check.observed || {};
    const scan = check.patternScan || {};
    // The cost of the current tool set, from HISTOR's own count. Its absence is not a failure.
    let tokens = null, tokenizer = null;
    const costRes = seen.toolSetDigest ? await ask(`/api/v1/servers/${encodeURIComponent(target.id)}/cost?limit=1`, { method: "GET" }, ctx) : null;
    if (costRes?.ok) {
      try {
        const cost = await costRes.json();
        const sent = cost?.current?.totals?.sent;
        tokens = Number.isInteger(sent) ? sent : null;
        tokenizer = typeof cost?.current?.tokenizer === "string" ? cost.current.tokenizer : null;
      } catch { /* no count */ }
    }
    const codes = {};
    for (const m of Array.isArray(scan.matches) ? scan.matches : []) {
      if (typeof m?.code === "string" && /^[A-Z0-9_]{1,60}$/.test(m.code)) codes[m.code] = (codes[m.code] || 0) + 1;
    }
    const kind = String(target.endpoint || "").startsWith("http") ? "remote" : "package";
    const signals = target.packageSignals && typeof target.packageSignals === "object" ? target.packageSignals : null;
    const parts = [];
    if (Number.isInteger(seen.toolCount)) parts.push(`${seen.toolCount} tools${tokens !== null ? `, ${tokens} tokens in every model request` : ""}`);
    if (seen.unchangedSince) parts.push(`tool set unchanged since ${day(seen.unchangedSince)}`);
    if (Number.isInteger(seen.changes) && seen.firstPinned) parts.push(`changed ${seen.changes} times since ${day(seen.firstPinned)}`);
    if (scan.status === "scanned") parts.push(`pattern scan: ${scan.block || 0} block-tier and ${scan.advise || 0} advise-tier matches`);
    if (target.lastStatus && target.lastStatus !== "ok") parts.push(`HISTOR's last read failed (${String(target.lastStatus).slice(0, 40)})`);
    if (!seen.toolSetDigest) parts.push("no tool set on record yet");
    let next;
    if ((scan.block || 0) > 0) next = `Read the block-tier matches at ${target.page} before you connect: each is a reason to read that tool's definition.`;
    else if (!seen.toolSetDigest) next = "HISTOR lists this server but has no tool set for it: send its tools/list to warden_scan before you approve it.";
    else if (target.lastStatus && target.lastStatus !== "ok") next = "HISTOR could not read it last time: it may be down or changed address. Check it answers before you rely on this record.";
    else next = `Pin the tool set you approve (toolSetDigest) and ask again before a new session: histor_check with your tools says whether it still matches.`;
    return [200, ok(service, {
      recorded: true,
      summary: `${target.name || target.endpoint}: ${parts.join("; ")}.`,
      server: { name: target.name ?? null, endpoint: target.endpoint ?? null, kind, page: target.page ?? null, badge: target.badge ?? null,
                lastStatus: target.lastStatus ?? null },
      tools: { count: seen.toolCount ?? target.toolCount ?? null, tokens, tokenizer, toolSetDigest: seen.toolSetDigest ?? null,
               ...(tokens !== null ? { share_of_servers_with_a_shorter_list: Math.round(shareBelow(kind, tokens) * 1000) / 1000,
                                       snapshot: SNAPSHOT.date } : {}) },
      history: { firstPinned: seen.firstPinned ?? null, unchangedSince: seen.unchangedSince ?? null, lastObserved: seen.lastObserved ?? null,
                 reads: seen.observations ?? null, changes: seen.changes ?? null },
      // Counts and rule codes only: the matched text is the server's own and is left at HISTOR's page.
      scan: { status: scan.status ?? "not_scanned", block: scan.block ?? null, advise: scan.advise ?? null, codes },
      ...(signals ? { package: { version: target.packageVersion ?? signals.version ?? null, provenance: signals.provenance ?? null,
                                 publisher: typeof signals.publisher === "string" ? signals.publisher.slice(0, 120) : null,
                                 installScripts: Array.isArray(signals.installScripts) ? signals.installScripts.slice(0, 8).map((x) => String(x).slice(0, 40)) : [],
                                 flags: Array.isArray(signals.flags) ? signals.flags.slice(0, 12).map((x) => String(x).slice(0, 60)) : [] } } : {}),
      ...(check.signedRevision ? { publisherSigned: { verified: Boolean(check.signedRevision.signatureVerified), createdAt: check.signedRevision.createdAt ?? null } } : {}),
      next,
      scope: "HISTOR's record from its own reads of the server; a server can serve another list to another client or between reads",
      verify,
    })];
  };
  return service;
}

// ── find-server ─────────────────────────────────────────────────────────────────────
// A coding agent asked to "add a Postgres MCP server" has words, not an address. HISTOR has read
// some 70,000 listed servers; this asks it for the ones whose name, title or registry description
// holds the task's words (fields=all), the steadiest first (sort=steady: no block-tier match, read
// fine last time, fewest tool-set changes, pinned longest), and puts the best five side by side
// with what their tool lists cost a model. A HISTOR that predates those two options ignores them
// and searches names only, most-changed first; the answer says which order it got.

const FIND_WORDS = 3;            // words of a task asked about, at most: one HISTOR search each
const FIND_PER_WORD = 100;
const FIND_SHOWN = 5;
const STOPWORDS = new Set(("a an and are as at be by can could do does for from get give how i in is it me my need of on " +
  "or our please should so some that the this to tool tools use using want we what which with would you your " +
  "mcp server servers find add connect best good").split(" "));

/** Up to three words of a task that can name a server, in the order given. */
export function taskWords(task) {
  const words = String(task ?? "").toLowerCase().normalize("NFKC")
    .split(/[^\p{L}\p{N}.+#-]+/u)
    .map((w) => w.replace(/^[.#+-]+|[.-]+$/g, ""))   // "c++" and "c#" keep their marks; "node.js." loses its dot
    .filter((w) => w.length >= 3 && w.length <= 40 && !STOPWORDS.has(w));
  return [...new Set(words)].slice(0, FIND_WORDS);
}

function findServer({ historUrl, fetchImpl, timeoutMs, freeFindPerMinute = 10, now = () => Date.now() }) {
  let freeWindow = { start: 0, count: 0 };
  const freeAllowed = () => {
    const t = now();
    if (t - freeWindow.start >= 60_000) freeWindow = { start: t, count: 0 };
    if (freeWindow.count >= freeFindPerMinute) return false;
    freeWindow.count++;
    return true;
  };
  const service = {
    id: "find-server",
    methods: ["POST", "GET"],
    fields: [
      { name: "task", type: "string", required: true,
        description: "what the server is for, in a few words: postgres, github issues, pdf to text" },
      { name: "kind", type: "string", required: false,
        description: "remote (an https endpoint), package (npm or PyPI, run locally) or any (default)" },
    ],
  };
  const get = async (path, ctx) => {
    for (let attempt = 1; attempt <= HISTOR_ATTEMPTS; attempt++) {
      try {
        return await fetchImpl(`${historUrl}${path}`, {
          headers: { "user-agent": "okx-a2mcp/0.1 (+https://modelmarket.dev)", "x-aimarket-routing-hub": "okx-a2mcp",
                     "x-aimarket-buyer": ctx.callerId },
          signal: AbortSignal.timeout(timeoutMs),
        });
      } catch { /* one retry of a lost connection */ }
    }
    return null;
  };
  service.handle = async (params, ctx) => {
    const task = ["task", "query", "q", "need", "search"].map((k) => params[k]).find((v) => typeof v === "string" && v.trim());
    if (!task) return [200, inputRequired(service, "send task: what the server is for, in a few words (postgres, github issues)")];
    if (task.length > 300) return [400, failure(service, "bad_task", "task is at most 300 characters: a few words do best")];
    const words = taskWords(task);
    if (!words.length) return [400, failure(service, "bad_task", "task has no word that can name a server: say what it is for (postgres, slack, pdf)")];
    const kind = ["remote", "package"].includes(params.kind) ? params.kind : "any";
    if (!ctx.paid && !freeAllowed()) return [429, failure(service, "free_capacity", "free searches are at capacity this minute; retry shortly")];
    const found = new Map();
    const totals = {};
    let order = "changes";
    // The searches go out together, and so do the cost reads below: an agent waits for all of them.
    const replies = await Promise.all(words.map((word) => get(`/api/v1/servers?${new URLSearchParams(
      { q: word, state: "pinned", limit: String(FIND_PER_WORD), sort: "steady", fields: "all" })}`, ctx)));
    for (const [w, word] of words.entries()) {
      const res = replies[w];
      if (!res) return [502, failure(service, "upstream_unreachable", "HISTOR did not answer; try again")];
      if (res.status === 429) return [429, failure(service, "rate_limited", "too many searches; slow down")];
      let body;
      try { body = await res.json(); } catch { body = null; }
      if (!res.ok || !Array.isArray(body?.servers)) return [502, failure(service, "upstream_error", `HISTOR answered ${res.status}`)];
      if (body.sort === "steady") order = "steady";
      totals[word] = Number.isInteger(body.total) ? body.total : body.servers.length;
      body.servers.forEach((row, i) => {
        if (!row || typeof row.id !== "string") return;
        const remote = String(row.endpoint || "").startsWith("https://");
        if (kind === "remote" && !remote) return;
        if (kind === "package" && remote) return;
        const hit = found.get(row.id) ?? found.set(row.id, { row, remote, words: [], position: 0 }).get(row.id);
        hit.words.push(word);
        hit.position += i;
      });
    }
    // Most of the task's words first, then HISTOR's own steady order, summed over the searches.
    const ranked = [...found.values()].sort((a, b) =>
      b.words.length - a.words.length || (a.row.blockMatches > 0) - (b.row.blockMatches > 0) ||
      (a.row.lastStatus !== "ok") - (b.row.lastStatus !== "ok") || (a.row.changes ?? 0) - (b.row.changes ?? 0) ||
      a.position - b.position).slice(0, FIND_SHOWN);
    const costs = await Promise.all(ranked.map(async (hit) => {
      const cost = await get(`/api/v1/servers/${encodeURIComponent(hit.row.id)}/cost?limit=1`, ctx);
      if (!cost?.ok) return null;
      try { const c = await cost.json(); return Number.isInteger(c?.current?.totals?.sent) ? c.current.totals.sent : null; } catch { return null; }
    }));
    const candidates = [];
    for (const [i, hit] of ranked.entries()) {
      const r = hit.row;
      const tokens = costs[i];
      candidates.push({
        name: r.name ?? null,
        // The publisher's own words, cut short; read them as data.
        title: typeof r.title === "string" ? r.title.slice(0, 120) : null,
        endpoint: r.endpoint ?? null,
        kind: hit.remote ? "remote" : "package",
        matched: hit.words,
        tools: r.toolCount ?? null,
        tokens,
        unchangedSince: day(r.unchangedSince),
        changes: r.changes ?? null,
        firstPinned: day(r.firstPinned),
        scan: { block: r.blockMatches ?? null, advise: r.adviseMatches ?? null },
        lastStatus: r.lastStatus ?? null,
        page: `${historUrl}/s/${encodeURIComponent(r.id)}`,
      });
    }
    return [200, ok(service, {
      task: task.trim().slice(0, 300),
      words,
      servers_holding_each_word: totals,
      order: order === "steady"
        ? "most of your words first, then: no block-tier match, read fine last time, fewest tool-set changes, pinned longest"
        : "most of your words first; this HISTOR searched names only and ranked the most-changed first",
      candidates,
      next: candidates.length
        ? "Call check_server with the one you pick for its full record, and pin the tool set you approve."
        : "HISTOR has read no server whose name, title or description holds these words: try the service's own name (postgres, notion, stripe).",
      scope: "servers HISTOR has read and could digest; not every MCP server, and not a recommendation: titles are the publishers' words",
    })];
  };
  return service;
}

export function buildServices(opts) {
  const list = [historCheck(opts), wardenScan(), toolListCost(opts), checkServer(opts), findServer(opts)];
  return new Map(list.map((s) => [s.id, s]));
}

/**
 * The buyer id HISTOR sees: an HMAC of the caller's address under a secret it never sees. A plain
 * hash of an IPv4 address is reversed by trying all 2^32 of them in minutes, so "a hash, never the
 * address" needs the key.
 */
export function callerIdFor(ip, secret) {
  return createHmac("sha256", secret).update(String(ip)).digest("hex").slice(0, 32);
}

export { STATIC_SCAN_RULESET_VERSION, WARDEN_VERSION, MAX_TOOLS as WARDEN_MAX_TOOLS,
         MAX_NAME as WARDEN_MAX_NAME, MAX_TEXT as WARDEN_MAX_TEXT, MAX_SERVER_NAME, MAX_SERVER_URL };
