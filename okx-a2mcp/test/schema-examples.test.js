import { test } from "node:test";
import assert from "node:assert/strict";
import { PROFILES, describedSchema } from "../src/mcp/profiles.js";

// Parameters a model fills from the task get an example value (2026-12-14). These are left without
// one on purpose: the caller's own VAT number, and the parts of a signed x402 payment, which only the
// caller's wallet can produce.
const NO_EXAMPLE = new Set(["vat_check.requester_vat", "x402_check.x_payment", "x402_check.requirements",
  "x402_check.authorization", "x402_check.signature"]);

const typeOf = (v) => (Array.isArray(v) ? "array" : Number.isInteger(v) ? "integer" : typeof v);
function fits(value, prop, where) {
  const types = [].concat(prop.type ?? []);
  if (types.length) {
    const t = typeOf(value);
    assert.ok(types.includes(t) || (t === "integer" && types.includes("number")), `${where}: ${JSON.stringify(value)} is ${t}, not ${types}`);
  }
  if (prop.enum) assert.ok(prop.enum.includes(value), `${where}: ${value} not in enum`);
  if (typeof value === "string") {
    if (prop.maxLength) assert.ok(value.length <= prop.maxLength, `${where}: longer than maxLength`);
    if (prop.minLength) assert.ok(value.length >= prop.minLength, `${where}: shorter than minLength`);
  }
  if (typeof value === "number") {
    if (prop.minimum !== undefined) assert.ok(value >= prop.minimum, `${where}: below minimum`);
    if (prop.maximum !== undefined) assert.ok(value <= prop.maximum, `${where}: above maximum`);
  }
  if (Array.isArray(value) && prop.items) value.forEach((v, i) => fits(v, prop.items, `${where}[${i}]`));
  if (prop.maxItems) assert.ok(!Array.isArray(value) || value.length <= prop.maxItems, `${where}: too many items`);
}

test("every parameter a model fills has an example, and every example fits its schema", () => {
  const seen = new Set();
  for (const profile of Object.values(PROFILES)) {
    for (const tool of profile.tools) {
      for (const [key, prop] of Object.entries(tool.inputSchema?.properties ?? {})) {
        const where = `${tool.name}.${key}`;
        if (seen.has(where)) continue;
        seen.add(where);
        if (NO_EXAMPLE.has(where)) { assert.equal(prop.examples, undefined, `${where} should have no example`); continue; }
        assert.ok(prop.examples?.length || prop.enum?.length, `${where} has neither examples nor enum`);
        for (const value of prop.examples ?? []) fits(value, prop, where);
      }
    }
  }
  assert.ok(seen.size > 50);
});

test("the provider's own description and examples win over the door's", () => {
  const schema = { type: "object", properties: { a: { type: "string", description: "theirs", examples: ["x"] }, b: { type: "string" } } };
  const out = describedSchema(schema, { a: "ours", b: "ours" }, { a: ["y"], b: ["z"] });
  assert.deepEqual(out.properties.a, { type: "string", description: "theirs", examples: ["x"] });
  assert.deepEqual(out.properties.b, { type: "string", description: "ours", examples: ["z"] });
  assert.equal(describedSchema(schema), schema);
});
