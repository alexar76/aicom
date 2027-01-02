// One list for MCP discovery, HTTP validation and the web form.
export const operations = ["added", "removed", "required", "optional", "type-changed", "enum-added", "enum-removed",
  "constraint-changed", "description-changed", "item-required", "item-optional", "schema-changed"];
export const schemaTypes = ["array", "boolean", "integer", "null", "number", "object", "string"];
export const argumentFilters = {
  argument: { type: "string", minLength: 1, maxLength: 256, examples: ["company_number"], description: "Exact top-level input property. Requires tool." },
  operation: { type: "string", enum: operations, description: "Only this edit to argument" },
  fromType: { type: "string", enum: schemaTypes, description: "Type lost in a type-changed edit" },
  toType: { type: "string", enum: schemaTypes, description: "Type gained in a type-changed edit" },
};
export const filterKeys = ["tool", "field", ...Object.keys(argumentFilters)];
export const historyFields = ["inputSchema", "outputSchema", "description", "annotations", "title"];

// Only constants and allowlisted selector names enter hints or metrics. Never
// quote an unknown key, credentials, query string or a caller's target.
export function targetIssue(params, strict) {
  const keys = ["endpoint", "name", "package", "targetId"].filter(key => Object.hasOwn(params, key));
  if ("url" in params || "server" in params) {
    return ["selector_alias", "Use endpoint for an HTTPS URL or name for a registry entry. Remove url and server."];
  }
  if (strict && Object.keys(params).some(k => ![...keys, "since", "until", ...filterKeys].includes(k))) {
    return ["unknown_field", "Remove unsupported keys. Use only inputs from the published tool schema."];
  }
  if (!keys.length) return ["missing_target", "Add one of endpoint, name, package or targetId."];
  if (keys.length > 1) return ["multiple_targets", "Keep only one of endpoint, name, package or targetId."];
  const [key] = keys, value = params[key];
  if (typeof value !== "string" || !value.trim()) return ["empty_target", "Provide a nonempty string for " + key + "."];
  if (/[?#]/.test(value)) return ["target_suffix", "Remove the query and fragment from " + key + "."];
  if (/[\s\\\x00-\x1f\x7f\uD800-\uDFFF]/u.test(value) || Array.from(value).length > (key === "endpoint" ? 2000 : 500)) {
    return ["target_format", "Check the length of " + key + " and remove spaces, backslashes and control characters."];
  }
  if (key === "targetId" && !/^[0-9a-f]{16}$/.test(value)) return ["target_id", "Use 16 lowercase hex characters for targetId."];
  if (key === "endpoint") {
    let url;
    try { url = new URL(value); } catch { /* invalid below */ }
    if (!url || !/^https:\/\/[^/]+/i.test(value) || url.port === "0" || /^https:\/\/[^/]*@/i.test(value)) {
      return ["endpoint_format", "Give a valid HTTPS endpoint without credentials, query or fragment."];
    }
  }
  return null;
}
