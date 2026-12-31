# Terms and privacy policy live · 26 December 2026 UTC

Owner: «Да, публикуй». Responsible party "Modelmarket", no country (owner's choice). No lawyer has read the texts.

- https://modelmarket.dev/terms and /privacy: text in `docs/legal/`, built by `scripts/build_legal_pages.py`, installed in
  `/var/www/modelmarket-root/`. A change = edit, build, copy the two html files; nginx needs no reload.
- `histor.modelmarket.dev/terms` and `/privacy` redirect there (301).
- Links: footer of every page under /tools/ (five languages), the tools privacy page. The latter now also names the 90 days in the monitor.
- Host: site files edited with `apex_root_files.py` (apex) and from main (HISTOR), `nginx -t`, reload. Previous files: `/root/legal-pages-20261226`
  on both hosts.
- okx-a2mcp: overlay `okx-a2mcp:legal-20261226` (7 files), 11:06:35 to 11:07:11. Before it, running files equalled main except the privacy text
  changed the same day. `doors.sh` (eight doors, x402 index) gives the same before and after. Rollback: `python3 rollout_container.py okx-a2mcp
  --image okx-a2mcp:server-cards-20261226 --health http://127.0.0.1:9485/health` in `/root/legal-tools-20261226`.

Checked from outside: all links on both pages 200, desktop and phone widths, other pages of both sites unchanged.
Not done: the hub's own pages (start, prices) do not link to the texts yet; that needs a hub release.
When the old hub containers are removed, change that row of the privacy table. (The row on refused connection attempts became 90 days the same day.)
