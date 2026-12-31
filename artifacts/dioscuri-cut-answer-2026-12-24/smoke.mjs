// Run inside the image, no network: a first answer cut at max_tokens with no text (what qwen/qwen4-max returned on
// 24 December 2026) must be asked for once more with four times the budget. The image before the change throws
// "malformed openai-compatible response" here.
import { createLlmClient } from "/app/dist/core/llm.js";

const log = { debug() {}, info() {}, warn() {}, error() {}, child() { return log; } };
const sent = [];
const answers = [
  "\n         \n\n" + JSON.stringify({ choices: [{ finish_reason: "length", message: { role: "assistant", content: null, reasoning: "thinking…" } }] }),
  JSON.stringify({ choices: [{ finish_reason: "stop", message: { role: "assistant", content: "the post" } }] }),
];
const fetchFn = async (_url, init) => {
  sent.push(JSON.parse(init.body).max_tokens);
  return new Response(answers.shift(), { status: 200 });
};
const client = createLlmClient(
  { provider: "openai-compatible", apiKey: "k", model: "m", baseUrl: "https://llm.test/v1", timeoutMs: 5000 },
  log,
  { fetchFn },
);
const text = await client.chat({ system: "s", messages: [{ role: "user", content: "q" }], maxTokens: 500 });
if (text !== "the post" || sent.join(",") !== "500,2000") { console.error("unexpected", text, sent); process.exit(1); }
console.log("dioscuri smoke ok");
