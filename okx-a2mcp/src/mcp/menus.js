import { readFileSync } from "node:fs";

// Keep older versioned paths reachable when adding releases.
export const menus = ["argus-0.7.2", "warden-0.46.0"].map(file => {
  const menu = JSON.parse(readFileSync(new URL(`./menus/${file}.json`, import.meta.url), "utf8"));
  const id = file.split("-")[0];
  return { id, path: `/tools/mcp/menus/${file}.json`, menu };
});
