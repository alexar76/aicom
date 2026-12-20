# Hugging Face Spaces: one per browser-only tool (prepared 2026-12-19, not uploaded)

Owner, 2026-12-19: list every service on its own wherever it can be added («Для людей: - делай»). Hugging Face lists
each Space separately in its search and on the profile; a static Space needs no server.

Five Spaces, each the English tool page from the portal build with its own copy of `explore.js`, `portal.js` and the
styles (MIT, same code as modelmarket.dev): `srt-to-text`, `remove-line-breaks`, `clean-tracking-links`, `compare-text`,
`image-to-pdf`. Links back carry `from=hf`; the canonical address stays modelmarket.dev. The structured data block and
language links are removed in the copy. Left out because they need our servers or live data: podcast catalogue, eSIM
prices, transcription quote, OCR and PDF info (engines), web search.

- Build: `python3 build.py <portal build folder> spaces` (portal folder from `services/guides/build.py`).
- Test: `NODE_PATH=<aicom>/node_modules node test.cjs`: every Space loads from its own files, the four text tools give
  the expected output, no page errors, no horizontal scroll at 390 px. 2026-12-19: 5 PASS.
- On a Space the anonymous usage event (`/services/event`) goes to the Space's own host and gets a 404. Nothing is sent
  to modelmarket.dev from there; visits show up in our funnel only when someone follows a `from=hf` link.

## Upload

2026-12-20: the owner made a fine-grained token for this (name `podcast`; repo permissions: read, and create repos and
manage the repos this token creates, nothing else) and saved it to `~/.cache/huggingface/token` on the Mac. It cannot
write to the HISTOR dataset or any older repo. Spaces rebuilt the same day from main (eSIM count 38, country widget fix),
5 PASS.

    uv run --no-project --with huggingface_hub python -I upload.py

It checks the account, creates the five Spaces, uploads each folder, reads the file list back and writes
`receipts.json`. A second run stops at the receipt. The token is read by huggingface_hub and never printed.
