# Repair loop on admin-vps: better checks and other models · 26 December 2026 UTC

Owner: «Выкатить на admin-vps. Обновлю три службы починки и отклоню две ноябрьские ветки; фабрику не трогаю», then on the model:
«дипсик туда сделай или квена если опенроутер».

## What runs now

| Service | Image | Since (UTC) | Files from main |
|---|---|---|---|
| `momus-backend` | `repair-fixes-20261226:momus-backend` | 13:49:46 | `codescan/vulnetix_classes.py`, `targets/code.py`, `engine/remediation.py` |
| `skopos-remediation` | `repair-fixes-20261226:skopos-remediation` | 13:49:51 | `conductor.py` |
| `remediation-fixer` | `repair-fixes-20261226:remediation-fixer` | 13:55:12 | `remediation_fix.py`, `remediation_code_guides.py`, `remediation_patch_checks.py` (new) |

Main at `613c0692d`. One layer on the images that ran before; every replaced file was the version the change was made from. The smoke
checks pass in the new images and fail in the old ones. Both compose files name the new images.

Left out: `momus-verifier`. It has an August version of `engine/remediation.py`; it does not read code, and this change only adds text for
code findings. Its line in the compose file still names the image of 31 October, although it runs `momus-modelmarket-20261226`.
The hand-made fix of `ai_market_protocol_v2.py` (`b80ffd2c3`) belongs to the factory and is a separate roll.

## Models

The fixer had one model for every attempt, `minimax/minimax-m3`: the default of the factory's OpenRouter setup, nobody chose it. Now
`deepseek-flash` (DeepSeek's own API, V4.1) writes the fixes, and `qwen/qwen4-max` through OpenRouter answers when DeepSeek does not.
Settings only: `/data/config/model_providers.yaml` in the fixer's volume. `llm_pricing.yaml` beside it gives the monthly budget real prices.

The two questions of November, first attempt, no reviewer's hint, 3 runs each at 13:51 (24 answers):

| Model | Right | Seconds |
|---|---|---|
| deepseek-flash | 6 of 6 | 21-77 |
| qwen4-max | 6 of 6 | 32-58 |
| minimax-m3 | 6 of 6 | 17-61 |
| deepseek-v4-pro | 5 of 6, one refused by the rule | 90-158 |

"Right" means: the fixer's checks pass, and of the tests of the file's own route only those fail that ask for more than the finding
(one lookup instead of two, the wording of the error, the separate bug with an empty budget). Two findings of one kind in one file: this
does not rank the models in general, and minimax-m3 does as well here once the guide is right. The guide mattered more than the model.

One earlier run each, at 13:47, went worse: deepseek-v4-pro gave the helper the base URL without its path, so every search would have gone
to `/`; qwen4-max renamed the header `X-AIMarket-Sandbox-Visitor`. Both patches were safe, both broke the call, and every check passed them.
So the fixer now refuses a VX-918 patch that loses a URL path or a header name (`dropped_call_parts`), and the guide says so. It refuses
those two, and none of 14 past fixes of this kind.

## Checked on the server

- With the live settings and the new guide, both questions: right at the first attempt, 25 s and 33 s.
- With a DeepSeek key that is refused: 401, then `qwen/qwen4-max` answered.
- Spend of all model checks: booked on its own account, `__remediation__model-check-2026-12-26`, not on the repair budget
  (the first four answers, about 0.03 USD, went to the December repair account).
- The two November branches are recorded as rejected, with the reason (13:50:07): `momus/fix-mom-5ae46e61c5e84605-3`,
  `momus/fix-mom-5a38279368ae41a1-3`. The branches themselves are kept. Main no longer has the finding.

Not seen yet: a real ticket through the new code. The next practice slot is free after 15:52 UTC. The loop still does not run a code patch;
a person reads the branch.

## Rollback

On the server, `/root/repair-fixes-20261226/roll.sh rollback-fixer | rollback-conductor | rollback-momus`. `rollback-fixer` also brings back
the old model settings. Previous containers are kept, stopped, as `*-security-prev-*`.
