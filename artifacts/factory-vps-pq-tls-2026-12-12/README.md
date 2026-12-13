# Hybrid post-quantum TLS on factory-vps (modelmarket.dev), 2026-12-12

Owner: «делай factory-vps тоже гибридным TLS», after competing-lab (`../competing-lab-pq-tls-2026-12-12/`).

Before: X25519 only (Ubuntu 24.04, OpenSSL 3.0.13, nginx 1.24). 25 server blocks, 26 names, 25 of them on this host.

Change (17:31:53 UTC): `nginx.service` runs the same `/etc/nginx` config inside `nginx@sha256:de707b13…` (nginx 1.31.11,
OpenSSL 3.5.10) with host networking, drop-in `/etc/systemd/system/nginx.service.d/zz-pq-container.conf` (copy here).
Mounts, read-only except logs and the pid folder: `/etc/nginx`, `/etc/letsencrypt`, `/etc/ssl`, `/var/www`,
`/opt/emporion/src/symmartys/docs/landing`, `/var/log/nginx`, `/run/nginx-pq` (as the container's `/run`).

Difference from competing-lab: 11 of the 23 certificate lineages here renew with certbot's **nginx** installer, which runs
the host binary's `nginx -t` and `nginx -s reload`. The container therefore shares the host PID namespace
(`--pid host`) and writes its pid to `/run/nginx-pq/nginx.pid`, and `/run/nginx.pid` links there. Host `nginx -s reload`,
`/etc/init.d/nginx rotate` (logrotate) and the deploy hook all signal the real master. logrotate is unchanged.

Checked after: every name on this host negotiates X25519MLKEM768 and still accepts X25519-only clients; HTTP codes as
expected (mcp 308, themis 307 redirects); HTTP/2 on modelmarket.dev; hub health 200, blog 200; host `nginx -s reload`,
`systemctl reload nginx`, `10-reload-nginx.sh` and `nginx rotate` keep the same master; `certbot renew --dry-run
--cert-name dolos.modelmarket.dev` (nginx installer) succeeded. The host's `nginx -t` (OpenSSL 3.0) still passes the
config, so the deploy hook's test keeps working.

Rollback: `/root/nginx-pq-20261212/rollback.sh`.

Updates: the image is pinned by digest; for OpenSSL fixes pull `nginx:mainline`, test with the drop-in's `-t` line,
change the digest in the drop-in on both hosts, `systemctl daemon-reload && systemctl restart nginx`.
