// Run inside the new image, no network: the second relay keeps its own state file and posts title + link only.
import { mkdtempSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { BlogHerald } from "/app/dist/keryx/blog.js";
import { Keryx } from "/app/dist/keryx/index.js";

const log = { debug() {}, info() {}, warn() {}, error() {}, child() { return log; } };
const dir = mkdtempSync(join(tmpdir(), "numbers-"));
const feedUrl = "https://histor.test/weekly/feed.xml";
const feed = (slugs) => `<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">` + slugs.map((s) =>
  `<entry><id>https://histor.test/weekly/${s}</id><title>MCP tool definitions, week ${s}: 7,486 servers changed</title>` +
  `<updated>2026-12-07T00:00:00Z</updated><link rel="alternate" type="text/html" href="https://histor.test/weekly/${s}"/></entry>`).join("") + `</feed>`;
let xml = feed([]);
const texts = [];
const keryx = new Keryx({ sinks: [], links: {}, log });
const herald = new BlogHerald({
  feedUrl, pollIntervalMin: 60, maxAgeHours: 48, maxPostsPerRun: 1, dataDir: dir, stateFile: "keryx-numbers.json", log,
  sinks: [{ name: "bluesky", async post(t) { texts.push(t); } }],
  compose: (post) => keryx.composeBlogPost(post, ""), now: () => Date.parse("2026-12-07T00:30:00Z"),
  fetchFn: async () => new Response(xml, { status: 200 }),
});
await herald.pollOnce();
xml = feed(["2026-W49"]);
await herald.pollOnce();
await herald.pollOnce();
const want = "MCP tool definitions, week 2026-W49: 7,486 servers changed\nhttps://histor.test/weekly/2026-W49";
if (texts.length !== 1 || texts[0] !== want) { console.error("unexpected posts", texts); process.exit(1); }
if (!existsSync(join(dir, "keryx-numbers.json")) || existsSync(join(dir, "keryx-blog.json"))) { console.error("state file"); process.exit(1); }
const blog = keryx.composeBlogPost({ title: "T", url: "https://x.test/blog/t/" });
if (blog !== "✎ New on the blog: T\nhttps://x.test/blog/t/") { console.error("blog head changed", blog); process.exit(1); }
console.log("dioscuri smoke ok");
