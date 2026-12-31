# HISTOR MCP one-identifier descriptions · full replay

The two tool descriptions now include “Fill exactly one identifier field, either endpoint or name.” The [tool list](tools-one-identifier.json) was captured through the local stdio `tools/list` entry point. Its two new sentences are the only differences from the [previous tool list](tools-identifier-only.json). All seven stdio tests passed.

The comparison uses the [previous replay](identifier-only-results.md) and repeats the same 32 [frozen requests](cases.json) at seed 21 on each model, with the [same settings and scoring rules](README.md#method). The local Qwen manifest was `b09f220407e0`. The inputs are synthetic and the recorded calls were never dispatched. [DeepSeek responses](one-identifier-deepseek.jsonl) · [Qwen responses](one-identifier-qwen.jsonl)

## Results

| Model | Direct strict passes | Clear borderline strict passes | Suitable clarifications | Requests with both fields filled |
| --- | ---: | ---: | ---: | ---: |
| DeepSeek Flash | 11/12 → 12/12 | 10/12 → 10/12 | 0/8 → 0/8 | 0 → 0 |
| Qwen 3.5 9B | 10/12 → 12/12 | 9/12 → 11/12 | 2/8 → 2/8 | 5 → 1 |

[Scores by case](one-identifier-scores.csv). Both models answered all 32 requests without provider errors.

- Qwen selected the intended first tool on all 24 determinate requests. Four of the five previous dual-field failures passed. In the remaining case (23), Qwen correctly selected `histor_check` and supplied the registry name and digest. It also constructed `https://io.example/catalog` from the name and put that URL in `endpoint`.
- DeepSeek now makes a single correct call on direct case 12. It still starts with `histor_server` on borderline comparison cases 20 and 24. The strict borderline score and the clarification score therefore stayed the same.

## Recount

Run from this directory:

```sh
python3 score.py --seed 21 --review one-identifier-review.json \
  one-identifier-deepseek.jsonl one-identifier-qwen.jsonl
```
