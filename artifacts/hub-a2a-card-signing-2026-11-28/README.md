# Signed A2A Agent Card and featured skills on modelmarket.dev, 2026-11-28

Why: Agenstry (agenstry.com/agents/modelmarket.dev) graded the hub's card 78/100 on 28 Nov. The points it withheld:
unsigned card (0/10), two skills only (6/10), unverified domain (5/10), no PKCE/mTLS (2/5). Owner: «всё делаем», then
for PKCE/mTLS «это значит не делаем». The hub has no OAuth or client certificates, so the card does not claim them.

## Change (aimarket-hub; see git log)

- `a2a.sign_agent_card`: one AgentCardSignature (A2A 1.0 §8.4): detached JWS, EdDSA (RFC 8037), protected header
  `{"alg":"EdDSA","typ":"JOSE","kid":"did:web:<host>#hub-ed25519","jku":"https://<host>/.well-known/jwks.json"}`,
  payload RFC 8785 of the card without `signatures`. Signed by the hub key (the did:web key, which also signs
  receipts and ARD trustManifests). Only a hub at an https origin root signs; one under a path stays unsigned.
- `GET /.well-known/jwks.json`: the hub key as an RFC 8037 JWK, `kid` as above (`application/jwk-set+json`).
- The card holds no proto3 default any more: the x402 extension's `"required": false` is left out (plain bool,
  false is its default), so §8.4.1 default-stripping is a no-op and the card verifies as fetched.
- `AIMARKET_A2A_FEATURED_SKILLS` (default none): skills naming kinds of offers the hub carries, each run through
  marketplace-invoke, examples = invoke data parts: `esim-quote` (Tutu JP-1-7 quote, free), `mcp-tool-history`
  (histor.check@v1, histor.changes@v1, free), `sensor-reading` (gaia.weather.read@v1, $0.001). Unknown ids are
  logged and dropped. Read once per process: the ARD manifest pins the card's bytes by digest.
- `a2a.verify_agent_card(card, jwks)`; docs/a2a.md section "The card's signature and featured skills".

Tests: `tests/test_a2a_card_signature.py` (12) + `tests/test_a2a.py`: 38 passed. One test re-verifies without the
hub's canonicalizer (sorted compact JSON + `cryptography`), and checks the JWKS key equals the did.json key.
Full hub suite: 4447 passed, 2 failed, 68 skipped; the two are the known pre-existing failures
(test_mandates_hardening TestJobTree, test_pipeline_provider free graph), which fail on clean main too.

## Rollout (server UTC)

| hub | host, container | switched | DB backup | previous container (rollback) |
|---|---|---|---|---|
| modelmarket.dev | factory-vps `modelmarket-hub` (+ THEMIS), after the 19:13:50Z payout run, borrowers = themis | 19:13:5xZ | `/root/hub-backups/modelmarket-hub-pre-cardsig-20261128T191350Z.db` | `modelmarket-hub-security-prev-1795893231861100318` |

Image `modelmarket-hub:adsb-availability-20261128-r3-cardsig-20261128` FROM the running
`adsb-availability-20261128-r3`; `build.sh` checked that the running a2a.py, api.py, hub_routes/agents.py and ard.py
equal main 524e9e6e2 and that the container held no files its image lacks. Env set by the roll:
`AIMARKET_A2A_FEATURED_SKILLS=esim-quote,mcp-tool-history,sensor-reading` (container config, not the compose file: a
compose recreate drops it and the featured skills, not the signature). Smoke in the image (no network, throw-away
key): signed, verifies, fails when changed, five skills, no `required` member.
Rollback: `cd /root/hub-cardsig-20261128 && python3 rollout_container.py modelmarket-hub --rollback`.
Other hubs: not rolled (the card change is on the apex only; hub.modelmarket.dev runs its own build).

## Checks after

- `node verify-card.mjs https://modelmarket.dev` (Node crypto, own JCS, no hub code): `verified: true`, header
  `{"alg":"EdDSA","jku":"https://modelmarket.dev/.well-known/jwks.json","kid":"did:web:modelmarket.dev#hub-ed25519","typ":"JOSE"}`,
  skills marketplace-search, marketplace-invoke, esim-quote, mcp-tool-history, sensor-reading.
- JWKS `x` = did.json `hub-ed25519` `x` = `lUgnD6FKzGU0gMaTVjtKzUbtIKd_aRqI3Kzn12vQio0`.
- The `mcp-tool-history` example (histor.changes@v1) sent as an A2A SendMessage data part: TASK_STATE_COMPLETED with
  result, receipt and provenance. The esim-quote example was not run, so no extra Tutu quote row (nothing to exclude).
- Health 200, healthy, 0 restarts, no tracebacks (two crawler 404s from strangers' manifests); THEMIS healthy; next
  payout run `success`; /.well-known/ard.json 200.

## Left for the owner

Agenstry domain claim (5 points): sign in at agenstry.com, open agenstry.com/agents/modelmarket.dev, "Verify
ownership" / "claim this listing", add the DNS TXT record they generate for modelmarket.dev at the DNS host, then
press verify there. Agenstry re-grades on its next probe (the card is probed several times a day).

## Agenstry after the owner's claim and re-probe (2026-11-28 ~19:50Z)

Owner added TXT `_agenstry-verify.modelmarket.dev` (seen on 1.1.1.1 and 8.8.8.8), Agenstry: "verified" 19:49:56,
"Operator verified". After "Re-probe now" the public page reads **92/100, A-grade**: JWS signature 10/10 ("Agent card
is JWS-signed and signature verifies"), skills 10/10 ("Declares 5 skills"). Left: Verified Identity 5/10 (wants a
company registry id in `provider.legalEntity`) and Security 2/5 (PKCE/mTLS, not done by owner's decision). Their
embeddable badge still showed 78 at that moment (cached image).

## Catalog binding (2026-11-28 ~20:00Z)

Agenstry's "Bind catalog" (a JSON catalog feed JWS-signed against `/.well-known/jwks.json`, for their verified-business
badge) has no public format. The owner entered the existing AI Catalog door, `https://modelmarket.dev/.well-known/ai-catalog.json`
(per-entry trust manifests signed by the hub key, kid `did:web:modelmarket.dev#hub-ed25519`), and Agenstry answered
**CATALOG BOUND**. No new route was built. The public page shows no verified-business badge yet (it also mentions an
LEI / KvK / Companies House registration); grade stays 92/100 A, "Domain control verified".
