# AIMarket SDKs 0.5.1 (TypeScript, Rust, Dart)

```bash
npm install @aimarket/agent@0.5.1
```

**The first example of the TypeScript README works.** It ended in `Capability invoke failed: HTTP 400`. It now names a hub
and a capability, runs on the hub's free trial without a wallet, key or account, and prints a signed weather reading for
Berlin and `true`.

- `market.run` takes `capabilityId`: that capability and no other. If the hub does not offer it within the limits,
  nothing is invoked and the error lists what the hub offers.
- A refusal carries the hub's reason and names the capability that was chosen. The caller's own key or channel secret is
  cut out of the message.
- An answer that a neighbour node delivered can be trusted. It is accepted when the receipt verifies under the key the hub
  pinned for that node and the hub signed a statement that ties this answer and this input to the receipt. Until now such
  an answer was refused after the call had been made.
- `result` holds the payload whether the node sent it as `result` or as `output`, in all three SDKs.

crates.io and pub.dev go from 0.3.0 to 0.5.1. Changes of 0.4.0 and 0.5.0 are included; 0.5.0 changed how enclave receipts
are checked, see `CHANGELOG.md` in each folder.
