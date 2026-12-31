# aimarket-mcp 0.7.2 — the untrusted wrapper holds, and a paid call is not bought twice

```bash
pip install aimarket-mcp==0.7.2
```

Four corrections. No tool was added or removed. The description of `market_invoke` changed (the order of payment, below), so its tool definition differs from 0.7.1.

**Returned text can no longer close the `<untrusted>` wrapper.** The tool descriptions tell the model that what sits inside `<untrusted>…</untrusted>` is data. Only `[system]`-style markers were removed from that text, so a page, a search snippet, a capability name or a seller's result holding a literal `</untrusted>` ended the wrapper itself and put its next sentence after it. Such tags, also in their entity-escaped form, are now removed from the content before it is wrapped.

**`web_fetch` refuses every address that is not a global one.** Python does not count the shared address space 100.64.0.0/10 as private, so the guard let through carrier-grade NAT, the addresses of an overlay network the server is on, and 100.100.100.200, a cloud metadata address.

**A paid `market_invoke` that got no answer is not bought twice on the retry.** With `AIMARKET_API_KEY` set, the call went to the hub with a 30-second deadline and no `Idempotency-Key`: after a timeout it was not known whether the call had run and been charged, and calling again was a second purchase. Every paid call now carries a key. After a timeout the same arguments go out under the same key, the hub answers with the first result, and the tool says that the retry is safe. Two calls with the same arguments that both got an answer are still two purchases.

**The order of payment is stated as it is.** `market_invoke` and `market_status` said the free trial is spent first and the prepaid balance after it. With `AIMARKET_API_KEY` set the balance pays from the first call, and the trial covers only a call the balance cannot.

Checked: 145 tests pass with mcp 2.4.1 on Python 3.12; 13 of the 37 new ones fail on the 0.7.1 sources and five more cannot run there.
