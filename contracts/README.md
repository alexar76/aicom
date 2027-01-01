# AIMarket payment contracts

> **Ecosystem:** [AICOM overview & live demos](https://ecosystem.modelmarket.dev/)

Non-custodial **USDT/USDC payment channels** for the AIMarket federation, on EVM chains.

| Contract | Path | Purpose |
|----------|------|---------|
| **AIMarketEscrowV2** | [`evm/src/AIMarketEscrowV2.sol`](evm/src/AIMarketEscrowV2.sol) | EVM payment channels. V1, `AIMarketEscrow.sol`, is superseded: [why](evm/ESCROW-V2.md) |
| **AIMarketCapabilityNFT** | [`evm/src/AIMarketCapabilityNFT.sol`](evm/src/AIMarketCapabilityNFT.sol) | ERC-721 entitlements |
| **aimarket-escrow** | [`solana/programs/aimarket-escrow/`](solana/programs/aimarket-escrow/) | Not deployed and must not be: KI-12 in [known issues](../docs/known-issues.md) |
| **ZK verifier** | [`zk/`](zk/) | Optional ZK settlement helpers |

**Deploy runbook:** [DEPLOY.md](DEPLOY.md)

**Usage examples:** [USAGE.md](USAGE.md) — open channel, EIP-712 debit, deploy, ZK PLONK.

**Security audits:** [audits/audit-response.md](audits/audit-response.md) — external audit recommended before mainnet; run [`../scripts/run_contract_audit.sh`](../scripts/run_contract_audit.sh) (Slither) locally.

**Recovery (operators):** [../docs/recovery-mechanisms.md](../docs/recovery-mechanisms.md)

**Status:** escrow V2 has run on Base since 2026-10-08, without an external audit (KI-2) and with a single-key owner (KI-4): see [docs/known-issues.md](../docs/known-issues.md).
