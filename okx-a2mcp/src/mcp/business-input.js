// The nine SYMMARTYS schemas combine top-level required fields with alternatives.
// Use the same names, examples and aliases as tools/list. Never repeat an argument
// or provider-supplied prose in a repair hint.
import { randomUUID } from "node:crypto";

export function businessInput(schema) {
  const { properties, required = [], anyOf = [{}] } = schema;
  const groups = anyOf.map(branch => [...new Set([...required, ...(branch.required ?? [])])]);
  const present = (key, value) => {
    if (properties[key].type === "array") {
      return Array.isArray(value) && value.length > 0 && value.every(v => typeof v === "string" && v.trim());
    }
    return typeof value === "string" && value.trim().length > 0;
  };
  const filter = params => Object.fromEntries(Object.entries(params ?? {})
    .filter(([k]) => Object.hasOwn(properties, k)));
  function choices(input) {
    return groups.map(keys => ({ keys, absent: keys.filter(k => !present(k, input[k])) }))
      .sort((a, b) => a.absent.length - b.absent.length);
  }
  function build(params) {
    const input = filter(params);
    return choices(input)[0].absent.length === 0 ? input : null;
  }
  function hint(params, forwarded) {
    // Hub errors may contain arbitrary text. Accept only alternatives made of
    // canonical field names for this tool. Discard a malformed group as a whole.
    const options = forwarded?.accepts ?? (Array.isArray(forwarded?.missing)
      ? (Array.isArray(forwarded.missing[0]) ? forwarded.missing : [forwarded.missing]) : []);
    const safe = Array.isArray(options) && options.length <= 16 && options.every(g =>
      Array.isArray(g) && g.length > 0 && g.length <= 16 &&
      g.every(k => typeof k === "string" && Object.hasOwn(properties, k)));
    const ranked = choices(filter(params));
    // If a company name is already present, ask only for country. Suppress
    // alternatives that ask for the same fields plus another identifier.
    const minimal = ranked.map(c => c.absent).filter((g, i, all) =>
      !all.slice(0, i).some(prev => prev.every(k => g.includes(k))));
    const accepts = forwarded ? (safe && options.length ? options : groups) : minimal;
    const complete = forwarded ? groups.find(g => accepts[0].every(k => g.includes(k))) : ranked[0].keys;
    const exampleKeys = [...new Set([...(complete ?? groups[0]), ...accepts[0]])];
    const example = Object.fromEntries(exampleKeys.filter(k => properties[k].examples?.length)
      .map(k => [k, properties[k].examples[0]]));
    const message = "Send " + accepts.map(g => g.join(" + ")).join(" or ") + ". Use your own values.";
    return { message, missing: accepts.length === 1 ? accepts[0] : accepts, accepts, example };
  }
  return { build, hint };
}

// Optional single-use correlation. There is no session on this transport.
// Match explicit echoes only, never infer a retry from an IP address.
export const RETRY_KEY = "modelmarket.dev/input-retry";
export function retryTickets(now) {
  const pending = new Map();
  return {
    issue(tool) {
      const token = randomUUID();
      if (pending.size >= 2048) pending.delete(pending.keys().next().value);
      pending.set(token, { tool, expires: now() + 300_000 });
      return token;
    },
    consume(tool, token) {
      const ticket = pending.get(token);
      if (!ticket || ticket.tool !== tool) return false;
      pending.delete(token);
      return ticket.expires > now();
    },
  };
}
