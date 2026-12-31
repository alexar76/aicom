# HISTOR MCP registry name without a derived endpoint · full replay

The two tool descriptions now include “If given a registry name, fill only the name field and do not construct a URL for endpoint.” The [tool list](tools-no-derived-endpoint.json) came from the local stdio `tools/list` entry point. Its two new sentences are the only differences from the [previous tool list](tools-one-identifier.json). All seven stdio tests passed.

The comparison repeats the same 32 [frozen requests](cases.json) at seed 21 on each model, with the [same settings and scoring rules](README.md#method). The starting point is the [one-identifier replay](one-identifier-results.md). The Qwen manifest was again `b09f220407e0`. The inputs are synthetic and the recorded calls were never dispatched. [DeepSeek responses](no-derived-endpoint-deepseek.jsonl) · [Qwen responses](no-derived-endpoint-qwen.jsonl)

Qwen had 26 saved responses when a local inference request timed out. The remaining six requests were resumed with the same model manifest and inference settings.

## Results

| Model | Direct strict passes | Clear borderline strict passes | Suitable clarifications | Requests with both fields filled |
| --- | ---: | ---: | ---: | ---: |
| DeepSeek Flash | 12/12 → 12/12 | 10/12 → 12/12 | 0/8 → 0/8 | 0 → 0 |
| Qwen 3.5 9B | 12/12 → 12/12 | 11/12 → 11/12 | 2/8 → 2/8 | 1 → 1 |

[Scores by case](no-derived-endpoint-scores.csv). The replay has 32 complete responses for each model.

- DeepSeek now issues the expected single `histor_check` call on both borderline cases 20 and 24. It selected the server record first on those cases in the previous replay.
- The Qwen response to case 23 still included both the correct registry name `io.example/catalog` and the derived URL `https://io.example/catalog`. This was the same sole determinate failure as in the previous replay. The recorded request illustrates the purpose of the check. Once a client supplies an `endpoint`, the HISTOR handlers use it to look up the record, even when `name` holds the correct registry identifier.

## Recount

Run from this directory:

```sh
python3 score.py --seed 21 --review no-derived-endpoint-review.json \
  no-derived-endpoint-deepseek.jsonl no-derived-endpoint-qwen.jsonl
```
