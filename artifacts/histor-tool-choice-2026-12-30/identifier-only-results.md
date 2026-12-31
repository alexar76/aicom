# HISTOR MCP identifier descriptions · full replay

The two tool descriptions now specify that `endpoint` accepts a full MCP URL and `name` accepts an MCP Registry identifier. The rest of each description remains in place. The [updated tool list](tools-identifier-only.json) came from an actual local stdio `tools/list` response. Compared with [the previous tool list](tools.json), the names, order, schemas and `histor_changes` definition matched exactly. All seven existing stdio tests passed.

Both models received all 32 [frozen requests](cases.json) at seed 21, using the [same settings and scoring rules as the original replay](README.md#method). The local Qwen manifest was again `b09f220407e0`. The inputs are synthetic and the recorded calls were never dispatched. [DeepSeek responses](identifier-only-deepseek.jsonl) · [Qwen responses](identifier-only-qwen.jsonl)

## Results

| Model | Direct strict passes | Clear borderline strict passes | Suitable clarifications |
| --- | ---: | ---: | ---: |
| DeepSeek Flash | 11/12 → 11/12 | 9/12 → 10/12 | 0/8 → 0/8 |
| Qwen 3.5 9B | 10/12 → 10/12 | 8/12 → 9/12 | 2/8 → 2/8 |

[Scores by case](identifier-only-scores.csv). Both providers answered all 32 requests.

- DeepSeek corrected the registry-identifier error in case 22. Its first tool matched in 22 of 24 determinate requests, down from 23. In cases 12 and 20 it asked for the server record before also proposing the requested comparison. Case 24 still proposed an unnecessary second call.
- Qwen selected the right tool on all 24 determinate requests in both runs. In the baseline it sent the registry identifier only in `endpoint` on six requests. With the new field descriptions it supplied `name` on all 11 registry-name requests, but also filled `endpoint` on five. In cases 03, 20 and 22 it repeated the registry identifier verbatim. In cases 10 and 23 it put an inferred URL there. Both tool handlers prefer a supplied `endpoint`, so all five are argument errors.
- The clarification counts did not change. On this suite the field hint improved one strict borderline result for each model, while duplicate identifier fields remained the principal Qwen failure.

## Recount

Run from this directory:

```sh
python3 score.py --seed 21 --review identifier-only-review.json \
  identifier-only-deepseek.jsonl identifier-only-qwen.jsonl
```
