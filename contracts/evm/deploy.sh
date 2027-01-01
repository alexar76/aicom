#!/usr/bin/env bash
# This script broadcast AIMarketEscrow V1, which is superseded: a depositor could take back the deposit
# for calls already served (contracts/evm/ESCROW-V2.md). It deploys nothing now.
cat >&2 <<'MSG'
contracts/evm/deploy.sh deployed escrow V1, which must not be used again (see contracts/evm/ESCROW-V2.md).

  Base mainnet:   ./scripts/deploy_escrow_lottery_base.sh escrow-v2            # simulation
                  ./scripts/deploy_escrow_lottery_base.sh escrow-v2 broadcast
  another chain:  contracts/DEPLOY.md, section 2
MSG
exit 1
