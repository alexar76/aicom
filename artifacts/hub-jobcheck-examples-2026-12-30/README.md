# JobCheck delivery example on modelmarket.dev

The example went live on 30 December 2026 at 13:22 UTC. It shows the two AIMarket test purchases and links to [Peter Ansinger’s independent check](https://github.com/x402-foundation/x402/issues/2833#issuecomment-8213556814) and [the merged JobCheck payment field PR](https://github.com/Ansinger/agent-field-lab-examples/pull/7).

- Source in main is `38a274782`. The two Python files that render the example were taken from that commit. The five receipt guides are in the same commit.
- The production image derives from `hub-3290-20261230:modelmarket-hub` (`sha256:f84761b0d945367176ec0872adc728b3c20fbe6dead6f38b782113d06345647c`). The new image is `modelmarket-hub:jobcheck-examples-38a274782` (`sha256:6893d24fc6dc5c2d97119dcc79cb2099c8d177674b0070dfadfa8a87ee610e34`).
- Before switching, the four files in [before.sha256](before.sha256) were checked against the running container. The two example files in the candidate matched main. The files that supply the Probity home section matched both main and production. All four hashes in [after.sha256](after.sha256) matched the new running container.
- Main also had `8f9471adb`, which changes federated trial routing and the payment canary. It was left out of this apex page rollout so that it can follow its own service release.
- The existing apex rollout script switched the Hub after the 13:22:19 UTC payout run and reattached THEMIS to the new Hub’s network namespace. The Hub and THEMIS both passed their HTTP health checks. The apex was the only Hub in this rollout.
- The candidate was tested with an isolated temporary database. [Public verification](public.json) records HTTP 200 on the five localized examples and home pages. Each example contained the full translated JobCheck text and both links. Each home response contained the Probity section and its three references. No new paid call was made for this page release.

Docker rollback containers on factory-vps are `modelmarket-hub-security-prev-1798636940961279030` and `themis-security-prev-1798636940961279030`. The rollout snapshot is `/root/security-rollbacks/modelmarket-hub-1798636940961279030/inspect.json`. The pre-roll SQLite backup is `/root/hub-backups/modelmarket-hub-pre-3290-20261230T132219Z.db`.
