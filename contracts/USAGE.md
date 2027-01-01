# AIMarket contracts — usage examples

> **Audit recommendation:** Before mainnet, commission an **independent third-party audit** of
> `AIMarketEscrowV2.sol` and `AIMarketCapabilityNFT.sol`. Track
> findings in [`audits/audit-response.md`](audits/audit-response.md) and run Slither locally via
> [`../scripts/run_contract_audit.sh`](../scripts/run_contract_audit.sh). Internal reviews live in
> [`audits/PAYMENT_LAYER_SECURITY_AUDIT.md`](audits/PAYMENT_LAYER_SECURITY_AUDIT.md) — they do **not**
> replace external audit.

**Status:** escrow V2 has run on Base since 2026-10-08 ([`evm/ESCROW-V2.md`](evm/ESCROW-V2.md)). There has been no external audit and the
owner is a single key, not a multisig: KI-2 and KI-4 in [`../docs/known-issues.md`](../docs/known-issues.md) are open, so keep deposits small.

---

## 1. EVM — open a payment channel

```solidity
// SPDX-License-Identifier: MIT
import {AIMarketEscrowV2} from "./AIMarketEscrowV2.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";

AIMarketEscrowV2 escrow = AIMarketEscrowV2(escrowAddress);
IERC20 usdc = IERC20(usdcAddress);

uint256 deposit = 100e6; // 100 USDC (6 decimals)
bytes32 channelId = keccak256(abi.encode(msg.sender, block.timestamp)); // any id not used yet
usdc.approve(address(escrow), deposit);
escrow.openChannel(channelId, address(usdc), deposit);
```

Full Foundry tests: [`evm/test/AIMarketEscrowV2.t.sol`](evm/test/AIMarketEscrowV2.t.sol).

---

## 2. EVM — EIP-712 debit authorization (off-chain sign → on-chain debit)

The hub and SDKs sign a **DebitAuthorization** struct compatible with `AIMarketEscrowV2.debitChannel`.

**TypeScript (aimarket-sdks):**

```typescript
import { MarketSigner } from "@aimarket/agent";

const { seedHex } = MarketSigner.generateEd25519Keypair();
const signer = new MarketSigner(seedHex, process.env.EVM_PRIVATE_KEY!);
const sig = signer.signDebitAuthorization({
  channelId: "0x…",
  hub: "0x…", // the hub key that will submit the debit
  token: usdcAddress,
  amount: 1_000_000n, // token minor units
  receiptId: "0x…", // 32 bytes, one per call
  nonce: 0n, // the channel's current nonce
  deadline: Math.floor(Date.now() / 1000) + 3600,
  chainId: 8453,
  verifyingContract: escrowAddress,
});
// sig.format → eip712:0x<r><s><v> — pass to hub invoke / settlement path
```

Cross-language vectors: [`../aimarket-sdks/test-vectors/debit_authorization.json`](https://github.com/alexar76/aimarket-sdks/blob/main/test-vectors/debit_authorization.json).

**Python (hub channel settlement):**

```python
from aimarket_hub.channels import ChannelStore

store = ChannelStore(path="data/channels.db")
# open_channel / debit_with_signature — see tests/test_channels.py
```

---

## 3. Deploy to testnet

```bash
cd contracts/evm
forge test -vv
forge script script/DeployEscrowV2.s.sol --rpc-url "$RPC_URL"   # simulation; settings in DEPLOY.md, section 2
```

Runbook: [`DEPLOY.md`](DEPLOY.md). Transfer ownership after deploy: [`evm/script/AcceptOwnership.s.sol`](evm/script/AcceptOwnership.s.sol).

---

## 4. Solana

The Solana escrow program must not be deployed and this workspace does not build it: KI-12 in
[`../docs/known-issues.md`](../docs/known-issues.md).

---

## 5. ZK — PLONK input validity (optional settlement helper)

```bash
cd contracts/zk
npm install
bash scripts/setup_plonk.sh   # universal setup — no ceremony

export AIMARKET_ZK_BACKEND=plonk
export AIMARKET_ZK_WASM=$PWD/build/input_validity_js/input_validity.wasm
export AIMARKET_ZK_ZKEY=$PWD/build/input_validity_plonk.zkey
export AIMARKET_ZK_VKEY_JSON=$PWD/verifier/verification_key.json
# unset AIMARKET_ZK_SIMULATED for real proofs
```

Details: [`zk/README.md`](zk/README.md), ceremony (Groth16 optional): [`zk/ZK_CEREMONY.md`](zk/ZK_CEREMONY.md).

---

## 6. Local Anvil drill (factory + Alien Monitor)

See [`../docs/uni-troubleshooting.md`](../docs/uni-troubleshooting.md) — spin Anvil, deploy escrow, wire `.env`, invoke via hub sandbox.

---

## 7. Coverage & CI

```bash
cd contracts/evm && make coverage   # forge coverage (local)
cd contracts/evm && forge test -vv
```

Factory CI runs backend + contract integration tests; satellite **acex** runs `forge test` on every push.
