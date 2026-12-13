# Hybrid post-quantum TLS on competing-lab, 2026-12-12

Owner's go-ahead: «да, делай после выкатки рынка» (after the DYNAMIS market rollout).

Before: every site of ours negotiated X25519 only (checked with OpenSSL 4.1.1 offering X25519MLKEM768 first):
modelmarket.dev, dynamis, histor. competing-lab runs Ubuntu 24.04 with OpenSSL 3.0.13, which has no ML-KEM.

Change (15:24:20 UTC): the host's `nginx.service` runs the SAME `/etc/nginx` config inside the official nginx image
(`nginx@sha256:de707b13…`, nginx 1.31.11, OpenSSL 3.5.10, Debian 13) with host networking, through the drop-in
`/etc/systemd/system/nginx.service.d/zz-pq-container.conf` (copy here). OpenSSL 3.5's default groups put
X25519MLKEM768 first, so no TLS setting changed. Mounts, all read-only except logs: `/etc/nginx`, `/etc/letsencrypt`,
`/etc/ssl`, `/var/www`, `/opt/dynamis/downloads`, `/var/log/nginx`. `systemctl start|stop|reload nginx` keep working,
so the certbot deploy hook, deploy scripts and `aicom-competing-nginx-watch` (is-active + :443) need no change.
`/etc/logrotate.d/nginx` postrotate now reopens logs with `docker exec nginx-pq nginx -s reopen` (falls back to the
old command).

Checked after: all nine sites (dynamis, hestia, hub, hunt, om, pantheon, trace, use, warden) negotiate
X25519MLKEM768 and still accept X25519-only clients; same HTTP answers (om redirects to modelmarket.dev as before);
`systemctl reload nginx` ok; access log written; the watchdog run passed; the DYNAMIS agent tunnel reconnected;
`certbot renew --dry-run --cert-name dynamis.modelmarket.dev` succeeded.

Rollback: `/root/nginx-pq-20261212/rollback.sh` (removes the drop-in, restores logrotate, restarts host nginx).

Not covered: factory-vps (modelmarket.dev, the hub) and the other hosts still offer X25519 only; the image is pinned
by digest, so OpenSSL security updates need a new digest (`docker pull nginx:mainline`, update the drop-in).
