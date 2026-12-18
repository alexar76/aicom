# Outside signals, and what was repaired after them · 18 December 2026 UTC

The review itself is in the sibling PromoMaterials tree, `outreach/outside-signals-2026-12-18.md`. This is the record of the changes it led to.

## modelmarket.dev: one host name, a root sitemap, an icon

A directory (402registry, its check of 6 December) listed three things, and all three held on 18 December: `/sitemap.xml` answered 404 although `robots.txt` names three maps, `www.modelmarket.dev` served every page with 200 and no redirect, and `/favicon.ico` answered 404 with no icon declared anywhere.

- Main 26cff878d and e66f82cbc. `deploy/nginx/apex_root_files.py` makes one edit in `deploy/nginx/modelmarket.dev.conf` and in the host's certbot-managed copy: GET and HEAD on `www` go to the apex with 301; `/sitemap.xml` answers with an index of the tools, blog and services maps; `/favicon.ico` and `/favicon.svg` are served from `/var/www/modelmarket-root/` (`deploy/nginx/static/modelmarket-root/`).
- A request with a body on `www` is answered as before, so an MCP or API client that was set up with `www` keeps working. The access log has no host field, so how many such clients exist is not known.
- Installed on factory-vps at 08:02 UTC; the comment next to the host-name comparison followed at 08:04. `nginx -t` passed both times. Site file before each step: `/root/nginx-backups/modelmarket.dev.20261218-080229-before-apex-root` and `…-080441…-before-apex-comment`. The lines added on the host equal the template's.
- Checked from outside: the root map is valid XML with the three addresses; both icon files equal main; `www` answers 301 to the same path and query on the apex for GET and HEAD, and 200 for a POST to `/mcp`; the apex answers as before on `/`, `/services`, `/robots.txt`, `/mcp`, `/ai-market/v2/health`, `/tools/`, `/blog/`.
- The hub's home page now declares the icon in `aimarket-hub/terminal-home.html`. That line is in main and not running: it goes out with the next hub roll. Until then a reader finds the icon at the conventional address only.
- The pre-push scan stopped the first push at the comparison of the request's host name. The value is compared with one fixed name and the redirect target is written out, so the line carries the scan's accept mark with that reason.

## The search count in the daily facts

The collector's facts said «google 1397» for HISTOR on 16 December. Of 15,431 requests with a Google referrer since 8 December, 15,296 came from one block of addresses, and a page was drawn in 38 of 4,070 (day, address) pairs.

- `multica/signals-watch/referrers.py` counts a visit from a search engine only when the same client also fetched a script, a style, a font or an image that day (main, 26 tests). The rest is one number, `counted.searchNotDrawn`. Outside pages that call the API or show a badge are counted as before.
- Installed on factory-vps and on the HISTOR host at 08:06 UTC; both ran the file of 3 December before (`cbe13ff7…`), kept beside the new one as `referrers.py.before-drawn-20261218`. The summaries for 17 December, written again by the new rule: HISTOR — Google 1, Baidu 12, 738 not drawn; modelmarket.dev — Baidu 3, Google 2, ChatGPT 1, 18 not drawn.

## Left to people

Section 225 of the colleague's task file: the reply to the directory that verified our MCP endpoint (alexar76/aimarket-hub#25), the hub's entry in the official MCP registry, and a look at aocr.org in an ordinary browser.

## Not done

- Two remarks of another directory (INITE Atlas): it found no price on the site and nothing on how the site handles data. The site has a privacy policy for the free tools only, and prices are stated on `/developers` and `/start`, not on the home page. Both need a text the owner approves and a hub roll for the home page.
- Release tags on GitHub for the hub 3.23.0 and HISTOR 0.14.15: there are no release texts for them yet.
