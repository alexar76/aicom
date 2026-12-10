# HISTOR incident publication, 2026-12-10

The report for the 8 December fork is public at <https://histor.modelmarket.dev/datasets/log-fork-2026-12-08/>. It was served directly through the existing nginx static dataset route on histor-new from commit `97d9234d1`. The publication added a new directory atomically. It did not roll or reconfigure nginx, HISTOR, PostgreSQL, the signer, or the witness jobs.

The two `histor.sth/v1` records in `fork-heads.json` were extracted from the two stored host exports at the shared tree size 4,419,696. The log issuer matches the current published issuer. Both Ed25519 signatures verified under that public key and changing a root caused verification to fail. The seven archived signature lines at size 4,419,348 verified under six independent witness operators, with a changed-root rejection for every line. The downloaded proof checker confirmed that public head size 4,627,849 at 04:24:42 UTC extends that witnessed checkpoint. The report, all four attachments, both stylesheets, the log page, the first rebuilt checkpoint, the issuer and health returned HTTP 200. The report and attachments matched the committed bytes.

## Successor witness coordination

| Operator | Route for the successor | Current evidence |
|---|---|---|
| Mullvad VPN AB | Witness Network staging 10qps list | The witness refreshes that list every 15 minutes. [Operator instructions](https://witness.stagemole.eu/about) |
| Markovian Protocol | Same list | The operator directs logs to Witness Network. [Operator instructions](https://markovianprotocol.com/get-witnessed.html) |
| Google TrustFabric | Same list | Ring Any Bells lists that feed. Its Ed25519 and ML-DSA-44 signatures represent one operator. [Operator instructions](https://transparency.dev/witnesses/) |
| Geomys | Same list | Navigli generally loads staging and testing lists every 15 minutes. [Operator instructions](https://geomys.org/witness/navigli) |
| IPng Networks | Same list | The network records IPng as using this list. [Witness table](https://witness-network.org/witness-tables/) |
| CrawlCheck | Direct email to Emmanuel Orta | Current participation was arranged by email at `contact@crawlcheck.io`. [HISTOR witness configuration](../../histor/deploy/witnesses.staging.json) |
| GDB Security | Same staging list | Gary Belvin said in his reply that he would be glad to witness a new log once listed. He is retaining the stored checkpoint for the old origin. |

The five staging policies document a shared route for enrollment. They provide no advance acceptance of this particular successor. The existing public thread is [Log request: histor.modelmarket.dev/log (staging, 10qps list)](https://lists.witness-network.org/mailman3/hyperkitty/list/participate@lists.witness-network.org/thread/J5ZRRQ2EQRVIFF7LL23TWMTL4AVCLYNZ/). Its existing sender is `alexar76@rambler.ru`; the list address is `participate@lists.witness-network.org`.

The eventual participation request calls for the exact new origin, Ed25519 vkey, a reachable checkpoint, a query rate and an operator contact. Once admitted, collect and verify signatures over the same first checkpoint before using it as a migration target. [Witness Network participation](https://witness-network.org/participate/)
