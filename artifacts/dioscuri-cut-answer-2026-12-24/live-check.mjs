// Real provider, new image: three spotlight-sized calls through the fixed client. Prints shapes only.
import { createLlmClient } from "/app/dist/core/llm.js";
const warns = [];
const log = { debug() {}, info() {}, warn(m, f) { warns.push({ m, ...f }); }, error() {}, child() { return log; } };
const client = createLlmClient(
  { provider: "openai-compatible", apiKey: process.env.DIOSCURI_LLM_API_KEY, model: process.env.DIOSCURI_LLM_MODEL, baseUrl: process.env.DIOSCURI_LLM_BASE_URL, timeoutMs: 30000 },
  log,
);
const system = "You are a witty community host for an open-source AI agents ecosystem. Write a spotlight post about one project: what it does, why it matters, one concrete example. 3 short paragraphs.";
const user = "Project: HISTOR, a public transparency log of MCP tool definitions. It records every change of a server's tool list with a signed checkpoint, and seven independent witnesses cosign the tree head.";
for (let i = 0; i < 3; i++) {
  const t0 = Date.now(); warns.length = 0;
  try {
    const text = await client.chat({ system, messages: [{ role: "user", content: user }], maxTokens: 500, temperature: 0.8 });
    console.log(JSON.stringify({ i, ok: true, ms: Date.now() - t0, chars: text.length, endsWithStop: /[.!?)"*\p{Emoji}]\s*$/u.test(text), widened: warns.filter((w) => w.m.startsWith("llm answer cut")).map((w) => [w.maxTokens, w.next, w.hadText]) }));
  } catch (e) {
    console.log(JSON.stringify({ i, ok: false, ms: Date.now() - t0, error: String(e.message).slice(0, 120), warns: warns.length }));
  }
}
