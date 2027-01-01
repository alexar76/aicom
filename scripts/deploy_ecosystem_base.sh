#!/usr/bin/env bash
# This script put FakeUSDT, escrow V1 and the capability NFT on Base mainnet in one go. Escrow V1 is
# superseded (contracts/evm/ESCROW-V2.md), so it deploys nothing now.
cat >&2 <<'MSG'
scripts/deploy_ecosystem_base.sh deployed escrow V1, which must not be used again (see contracts/evm/ESCROW-V2.md).

  escrow:  ./scripts/deploy_escrow_lottery_base.sh escrow-v2 [broadcast]
  NFT:     contracts/evm/deploy-nft.sh
MSG
exit 1
