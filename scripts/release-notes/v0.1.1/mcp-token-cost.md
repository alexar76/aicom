# mcp-token-cost 0.1.1 — a mistyped threshold is refused

```bash
npx mcp-token-cost@0.1.1
```

One correction, in the options that turn the tool into a check.

`--noise "50 tokens"` or `--budget 5k` became NaN, and every comparison with NaN is false: a list that grew from 1,000 to 9,000 tokens passed `check`, and the budget was never exceeded. `--fail-on critical` or `--fail-on HIGH` matched no severity, so the scan exited 0 whatever it found. The report looked normal each time, so the check looked configured and was off.

`--noise`, `--budget`, `--max-increase`, `--top` and `--window` now must be numbers, and `--fail-on` one of high, medium, low, info in any letter case. Anything else ends with exit code 2 and a line naming the option, before anything is scanned.

The GitHub Action passes its inputs to the same options, so a workflow with such a value now fails with that line instead of passing. `uses: alexar76/mcp-token-cost@v0.1.1`.

Checked: 44 tests pass; the two new ones fail on the 0.1.0 source.
