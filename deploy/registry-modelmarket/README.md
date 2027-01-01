# registry.modelmarket.dev

Our own minimal hub (`aimarket-protocol/minimal-hub`, profile `minimal-hub/1`) on factory-vps,
at `https://registry.modelmarket.dev`. It lists the ecosystem's services and the outside peers whose signed catalogues it
verified under pinned keys. It is rebuilt every six hours and has a page for people at `/`.

| What | Where on factory-vps |
|---|---|
| Builder (from a commit) | `/opt/minimal-hub/releases/<sha>/aimarket-protocol/{minimal-hub,conformance}`, `/opt/minimal-hub/current` → the live one |
| Config | `/etc/minimal-hub/hub.json` (root:minimal-hub 0640) = `hub.json` here |
| Signing key | `/etc/minimal-hub/hub.key` (minimal-hub 0600), created on the host by the first deploy, never copied off it |
| Site | `/var/www/registry` (written by the build, served by nginx) |
| Units | `minimal-hub-build.service` + `.timer` (00/6:17 UTC) from `aimarket-protocol/minimal-hub/deploy/` |
| nginx | `/etc/nginx/sites-available/registry.modelmarket.dev` = `nginx.conf` here; certificate by certbot `--webroot` |

## Deploy

```bash
deploy/registry-modelmarket/deploy.sh HEAD
python3 aimarket-protocol/conformance/run.py --hub https://registry.modelmarket.dev
```

Peers and their pins come from the reference hub's admitted peers (`/ai-market/v2/federation/peers`),
plus `mach402.dev`. Machina is refused until it publishes its signature as an object, and is then
listed on the next build. Our services are marked `"own": true`. They show as our own once each
names the registry back: `AIMARKET_OPERATOR_REGISTRY=https://registry.modelmarket.dev` on an
aimarket-hub service, or the `operator_registry` member in its discovery document. Until then they
are ordinary peers.

## Rollback

- **Release:** `ln -sfn /opt/minimal-hub/releases/<previous sha> /opt/minimal-hub/current && systemctl start minimal-hub-build.service`. deploy.sh prints the previous release.
- **Stop rebuilding:** `systemctl disable --now minimal-hub-build.timer`. The last site stays until its catalogue is 7 days old; after that crawlers refuse it.
- **Take the site down:** `rm /etc/nginx/sites-enabled/registry.modelmarket.dev && nginx -t && systemctl reload nginx`. A replaced config is kept as `…registry.modelmarket.dev.bak-<UTC time>`.
- **Remove entirely:** the three steps above, then `rm -rf /opt/minimal-hub /var/www/registry /etc/systemd/system/minimal-hub-build.*`, `systemctl daemon-reload`, `certbot delete --cert-name registry.modelmarket.dev`, and `userdel minimal-hub`. Keep `/etc/minimal-hub/hub.key` unless the identity is meant to end: a new key is a new hub to every peer that pinned this one.
