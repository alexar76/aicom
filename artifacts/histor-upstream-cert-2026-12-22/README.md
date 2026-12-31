# HISTOR's edge checks admin-vps by a certificate that renews itself, 2026-12-22

Owner: «ну сделай с автообновлением».

**Problem.** HISTOR's nginx (`histor-new`) reads the on-chain feedback files and MOMUS's receipts from admin-vps over
verified TLS. It checked a certificate for `histor.modelmarket.dev` kept on admin-vps. That name has pointed elsewhere
since the host moves, so admin-vps could not renew it (no renewal entry), and it expired at 09:20:58 UTC on 22 December.
From then on feedback files came from the edge's cache, and a file not in the cache answered 503.

**Change, 14:41 UTC.** `proxy_ssl_name momus.modelmarket.dev` in both snippets on `histor-new`
(`histor-erc8004-feedback-proxy.conf`, `histor-momus-receipt-proxy.conf`), nginx reloaded; the Host header still selects
the HISTOR vhost. Same change in `histor/deploy/nginx/snippets/*.example`. That certificate (valid to 9 February 2027) is
renewed by `certbot.timer` on admin-vps, whose deploy hook reloads nginx.

**Checked.** `certbot renew --cert-name momus.modelmarket.dev --dry-run`: succeeded. All three addresses answer 200, a missing
file answers 404 again (was 503), 12 feedback files are byte-identical to the source.

**Left as it is.** The expired copy on admin-vps, used only by its HISTOR vhost, which public DNS no longer reaches.

**Rollback.** `/root/erc8004-upstream-cert-20261222/*.before` on `histor-new`, reload nginx (it brings the failure back).
