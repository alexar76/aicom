# DIOSCURI image generator switched off · 24 December 2026, 20:44 UTC

The owner chose «Выключить» after the finding below. Host: admin-vps.

## What was found

- `aicom-local-image.service` (CPU text-to-image sidecar for DIOSCURI's banter posts, port 8766) was in a restart
  loop: `status=203/EXEC`, 164,159 restarts since the host booted on 5 December, one every 10 s. Its interpreter
  `/root/aicom/venv-local-image-security-20261031/bin/python` does not exist.
- The folder was removed between 2 November (the older `venv-local-image` was removed that day, and the sidecar
  ran on the `-security-20261031` one) and 5 December. No record of the removal was found: nothing in this
  repository or in the session notes, the host's auth logs go back to about 22 November and name logins, not commands; the journal starts on 22 December.
  `aicom-disk-cleanup` does not delete virtual environments.
- The model `stabilityai/sd-turbo` (4.9 GiB under `/root/aicom/data/.cache/huggingface`) was removed on
  23 December at 06:34 UTC in the approved cleanup (`artifacts/disk-cleanup-2026-12-23`). The sidecar was already
  dead then.
- DIOSCURI still had `content.images.aiProvider: "local"` with two images a week. Since its container started on
  5 December it tried 11 times; each try ended in `local: network error: fetch failed` and the post went out as
  text.
- The same loop was found once before, on 8 October, after 49 days; the environment was rebuilt then.

## What was changed

| Where | Before | After |
|---|---|---|
| `aicom-local-image.service` | enabled, restart loop | stopped and disabled (`systemctl disable --now`) |
| `/root/dioscuri/dioscuri.config.json`, line 118 | `"aiProvider": "local",` | `"aiProvider": "",` |
| container `dioscuri` | started 5 December | `docker restart` at 20:44:22 UTC, same image `aicom-security:dioscuri-ws-20261205` |

The file was written in place (same inode), because the container bind-mounts it read-only. Copy of the previous
file: `/root/dioscuri/dioscuri.config.json.bak-20261224-images`
(SHA-256 `6a61174c…`; the new file `803c6557…`).

Not changed: the unit file and its two drop-ins, the UFW rule for 8766 (nothing listens there now),
`DIOSCURI_IMAGE_BASE_URL` in `.env` (unused while the provider is empty), `aiMemesPerWeek`, the screenshot sidecar
`dioscuri-screenshot.service` (port 8767, running).

The restart was done with `docker restart`, not Compose: `/root/dioscuri/docker-compose.yml` names
`aicom-security:dioscuri-numbers-20261203`, the container runs `dioscuri-ws-20261205`. `docker compose up` there
would put the older image back.

## Check after the change

- 20:46:38 UTC: container healthy (the first two probes failed while the start-up pass took Discord guide
  screenshots, as on other starts); `/health` says `ok`, Telegram and Discord adapters on, knowledge base synced.
- The start log has `demo screenshot provider armed` and no `AI meme provider armed` line.
- No new journal lines from `aicom-local-image.service` after 20:44:30 UTC except the stop.
- Two `discord guide screenshot rejected` warnings for `https://magic-ai-factory.com/pulse/` ("page too sparse"):
  the same warning appears four times in the log before the restart, and the page answers 200.

## To turn it back on

1. Build the environment: `AICOM_VENV=/root/aicom/venv-local-image-security-20261031 bash scripts/install-local-image.sh`
   in `/root/aicom` (about 1.3 GB); the first request downloads the model again (4.9 GiB). On 24 December the disk
   was at 78 % with 22 GB free, so this brings it to about 84 %; the disk alert opens at 85 %.
2. `systemctl enable --now aicom-local-image.service`.
3. Put `"aiProvider": "local"` back in place, `docker restart dioscuri`.
4. Add a probe for port 8766 to the alerter, so that the next loss is seen the same day.

## Seen on the way, not looked into

Since 6 December DIOSCURI skipped about 24 scheduled posts with `malformed openai-compatible response` or
`Unterminated string in JSON`: the answer from `qwen/qwen4-max` arrives with leading whitespace lines before the
JSON body, or cut short. One to three posts on the days it happens.
