# Ownership proof for ConnectorRank on modelmarket.dev, 2026-12-20

Owner: «Подтверждай». ConnectorRank (get-agent-router.com, "a DataWeave company") lists every remote server of the
official MCP registry and checks it daily with `initialize` and `tools/list`. Its page for
`dev.modelmarket/coding-agents` said "Owner not verified". Times are UTC.

## How the directory verifies an owner (read on its `/verify` page, 08:45)

1. `GET /api/claim-token?subject=<registry name>` returns a token for that name.
2. The owner publishes the token at `https://<host>/.well-known/connectorrank-verify.txt`, or as a DNS TXT record
   `connectorrank-verify=<token>`, or in the README of the registry's GitHub repository.
3. The owner asks for a check: a pull request that adds the name to `claims/requests.txt` in the directory's
   collector repository, or a mail to support@get-agent-router.com. The next daily run sets the mark and keeps
   re-checking; the mark changes neither rank nor scores.

## Done

- Tokens taken for the eight registry names whose remote address is on this host: `dev.modelmarket/coding-agents`,
  `mcp-security`, `weather`, `symmartys`, `domains`, `esim`, `x402-jobs`, and `io.github.alexar76/aimarket-hub`.
  Eight different tokens. They are proofs to publish, not secrets.
- `deploy/nginx/static/modelmarket-root/connectorrank-verify.txt`: the eight tokens, one a line.
- `deploy/nginx/apex_root_files.py` adds one exact location for that file to the site file; applied to
  `deploy/nginx/modelmarket.dev.conf` and to the host's copy.
- factory-vps, 08:51–08:52: file installed as `/var/www/modelmarket-root/connectorrank-verify.txt`; site file backed
  up as `/root/nginx-backups/modelmarket.dev.20261220-085108-before-connectorrank`; the script added eight lines;
  `nginx -t` in the nginx container passed; reloaded at 08:52:27.
- After: `https://modelmarket.dev/.well-known/connectorrank-verify.txt` answers 200 `text/plain`, 200 bytes, equal to
  the repository file. `/`, `/tools/`, `/.well-known/ai-market.json`, `/favicon.ico`, `/sitemap.xml`, `/robots.txt`,
  `/funding.json`, `/blog/` answer 200 as before.

## Not done, and why

- **The request for the check.** The collector repository is not linked from the page and a GitHub search did not find
  it; a pull request there would be a GitHub write in any case. The mail is drafted for the owner:
  `PromoMaterials/outreach/connectorrank-claim-2026-12-20/mail.txt`.
- **Whether one file may hold several tokens** is not stated on their page. The mail asks; the fallback is eight DNS
  TXT records, which only the owner can add at the registrar.
- `dev.modelmarket/emporion` (deprecated on 19 December) and `io.github.alexar76/attested-memory` (another host,
  hub.attestedmemory.net) were left out.

## Rollback

On factory-vps: `cp -p /root/nginx-backups/modelmarket.dev.20261220-085108-before-connectorrank
/etc/nginx/sites-available/modelmarket.dev && docker exec nginx-pq nginx -t && systemctl reload nginx`, then remove
`/var/www/modelmarket-root/connectorrank-verify.txt`.

## Result, 2026-12-21

Checked on 2026-12-21 at 10:44 UTC without signing in: all eight pages say "Owner verified … Proved by a file on the
server's host on Dec 21, 2026" (`dev.modelmarket/coding-agents`, `mcp-security`, `weather`, `symmartys`, `domains`,
`esim`, `x402-jobs` and `io.github.alexar76/aimarket-hub`). One file with eight tokens, one a line, is enough; the DNS
fallback was not needed. `dev.modelmarket/emporion` was not claimed (its remote address is on another host) and stays
"unverified". The file must stay in place: their daily run reads it again.
