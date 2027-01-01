#!/usr/bin/env bash
# This script deployed the Solana program aimarket-escrow, which must not be deployed: it opens a channel on
# any token, a worthless one included (docs/known-issues.md, KI-12), and this workspace does not build it.
echo "contracts/solana/deploy.sh: aimarket-escrow must not be deployed, see KI-12 in docs/known-issues.md" >&2
exit 1
