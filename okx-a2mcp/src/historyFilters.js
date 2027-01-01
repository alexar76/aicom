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
