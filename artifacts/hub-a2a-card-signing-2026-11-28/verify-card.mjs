// node verify-card.mjs [origin] — fetch the Agent Card and the JWKS its jku names, verify the A2A 1.0 §8.4 signature
// with Node's own crypto (no hub code). JCS here = keys sorted by UTF-16 code unit + JSON.stringify, which equals
// RFC 8785 for a document without non-integer numbers; the script refuses any other number.
import { createPublicKey, verify } from "node:crypto";
const origin = (process.argv[2] || "https://modelmarket.dev").replace(/\/$/, "");
const b64u = (s) => Buffer.from(s.replace(/-/g, "+").replace(/_/g, "/"), "base64");
function jcs(v) {
  if (Array.isArray(v)) return "[" + v.map(jcs).join(",") + "]";
  if (v && typeof v === "object") return "{" + Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + jcs(v[k])).join(",") + "}";
  if (typeof v === "number" && !Number.isSafeInteger(v)) throw new Error("number this check does not canonicalize: " + v);
  return JSON.stringify(v);
}
const card = await (await fetch(origin + "/.well-known/agent-card.json")).json();
const [sig] = card.signatures || [];
if (!sig) { console.log("UNSIGNED"); process.exit(1); }
const header = JSON.parse(b64u(sig.protected).toString("utf8"));
const jwks = await (await fetch(header.jku)).json();
const jwk = jwks.keys.find((k) => k.kid === header.kid);
const { signatures, ...body } = card;
const input = sig.protected + "." + Buffer.from(jcs(body), "utf8").toString("base64url");
const ok = verify(null, Buffer.from(input, "ascii"), createPublicKey({ key: jwk, format: "jwk" }), b64u(sig.signature));
console.log(JSON.stringify({ header, skills: card.skills.map((s) => s.id), verified: ok }));
process.exit(ok ? 0 : 2);
