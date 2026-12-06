# Do-pack live rollout — 2026-12-06

Ships SYKE / Autobahn / Trafikverket / ČHMÚ air on GAIA and `vuln.cve.lookup@v1` on SYMMARTYS.

## What was switched

| service | host | new image | before → after | previous |
|---|---|---|---|---|
| GAIA backend | attested `gaia-gaia-backend-1` | `aicom-security:gaia-dopack-0.4.1-20261206` | v0.2.0 / 1127 devices → **v0.4.1 / 1155** (+12 syke +1 autobahn +15 cz-aq) | `aicom-security:gaia-pack-f7ec7cf26-audit2-20261202` (`gaia-gaia-backend-1-security-prev-1796539573626126536`) |
| SYMMARTYS | factory-vps `symmartys` | `symmartys:0.6.2-20261206` | v0.6.1 / 17 caps → **v0.6.2 / 18** (+`vuln.cve.lookup@v1`) | `symmartys:0.6.1-20261204` (`symmartys-security-prev-1796539513350487566`) |
| ATLAS | — | not rolled | legend already regenerated; no new map layer | — |

Compose pin: attested `/root/aicom/gaia/docker-compose.om-selfhost.yml` → new GAIA image (backup `*.pre-dopack-20261206`).

## Keys

| key | status |
|---|---|
| `GAIA_TRAFIKVERKET_API_KEY` | **absent** on attested `.env.gaia` / container — `trafikverket-road-01` not registered |
| `NVD_API_KEY` / `SYMMARTYS_NVD_API_KEY` | **absent** on factory-vps `/opt/emporion/.env` — SKU advertised; invoke fail-closed (`ok:false`) |

## Evidence

- https://iot.modelmarket.dev/health → `0.4.1`, `devices:1155`
- https://iot.modelmarket.dev/wot → 12 `syke-*`, 1 `autobahn-road-warnings-01`, 15 `cz-aq-*`
- https://iot.modelmarket.dev/ai-market/v2/manifest — river/road.events/air descriptions name SYKE / Autobahn / cz-aq
- https://modelmarket.dev/providers/symmartys/ai-market/v2/manifest — `release_version` 0.6.2, tool `vuln.cve.lookup`
- Apex Hub catalogue at switch time: SYKE/Autobahn/ČHMÚ strings present via GAIA federation; **`vuln.cve.lookup@v1` not yet** (crawl lag, typically ≤1 h)

## Rollback

```bash
# GAIA (attested; ProxyJump competing-lab if :22 refused from laptop)
cd /root/do-pack-rollout-20261206/kit-gaia
ROLLOUT_HEALTH_TIMEOUT=480 python3 rollout_container.py gaia-gaia-backend-1 \
  --image aicom-security:gaia-pack-f7ec7cf26-audit2-20261202 \
  --health http://127.0.0.1:9320/health
cp -p /root/aicom/gaia/docker-compose.om-selfhost.yml.pre-dopack-20261206 \
      /root/aicom/gaia/docker-compose.om-selfhost.yml

# SYMMARTYS (factory-vps)
cd /root/do-pack-rollout-20261206/kit-symmartys
ROLLOUT_HEALTH_TIMEOUT=120 python3 rollout_container.py symmartys \
  --image symmartys:0.6.1-20261204 \
  --health http://127.0.0.1:9351/health
```
