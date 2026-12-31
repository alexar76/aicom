# HISTOR MCP tool selection · 30 December 2026

This evaluation compares `histor_server` and `histor_check` on direct and borderline requests. The third tool, `histor_changes`, was offered in its normal position to preserve the stdio tool list. The requests use synthetic registry identifiers, endpoints, lists and digests. The runner captures native proposed calls and final text. It never dispatches a tool or contacts the test endpoints.

## Matched results

| Model and descriptions | Direct calls | Borderline, clear goal | Clarification |
| --- | ---: | ---: | ---: |
| DeepSeek Flash, baseline | 11/12 | 9/12 | 0/8 |
| DeepSeek Flash, revised roles | 12/12 | 12/12 | 2/8 |
| Qwen 3.5 9B, baseline | 10/12 | 8/12 | 2/8 |
| Qwen 3.5 9B, revised roles | 9/12 | 8/12 | 1/8 |

[Scores by case](scores.csv), [DeepSeek baseline](baseline-deepseek.jsonl), [DeepSeek revised](candidate-deepseek.jsonl), [Qwen baseline](baseline-qwen.jsonl), [Qwen revised](candidate-qwen.jsonl).

- DeepSeek's baseline got the first tool right on 23 of 24 determinate requests. One request for a client-observed list was routed to the server record (case 20). Two answers proposed an unnecessary second call and one put a registry identifier in `endpoint`. The revised version passed all 24 at seed 21. At seed 41, the same change improved direct calls from 11/12 to 12/12 and borderline calls from 9/12 to 10/12.
- Qwen's baseline got the first tool right on 24 of 24 determinate requests. All six strict failures were registry identifiers placed in `endpoint` instead of `name`. The revised roles left six such argument errors and introduced one wrong tool. The models reacted differently to the same descriptions.
- The revised roles did not reliably elicit clarification. DeepSeek succeeded on the two requests that explicitly asked for comparison while omitting the input. On the six vague “check this server” requests, both models used a tool in both conditions. This outcome is evaluated against the stated clarification policy.

## Focused field check

| Model | Baseline | Revised roles | Revised roles with explicit fields |
| --- | ---: | ---: | ---: |
| DeepSeek Flash | 6/6 | 6/6 | 6/6 |
| Qwen 3.5 9B | 2/6 | 4/6 | 6/6 |

With the explicit mapping, Qwen passed the four selected registry-name cases and retained both URL controls. The four registry-name cases all failed under the baseline. This follow-up selected known failures and does not estimate an improvement over the entire 32-case set. [DeepSeek responses](fields-deepseek.jsonl) · [Qwen responses](fields-qwen.jsonl)

The evidence supports stating the identifier mapping explicitly in both tool descriptions. The full role rewrite helped DeepSeek and reduced Qwen's strict score from 20/32 to 18/32 in the matched set. The test copies of the descriptions are in this directory. For a client that requires clarification on a generic request, the six vague cases also make a separate regression group for its routing instructions.

## Method

The 32 [frozen cases](cases.json) were written before the first run, with six direct requests for each tool, six borderline requests with a clear objective for each tool, and eight requests that call for clarification. Each subgroup is evenly split between English and Russian. Six of the clarification cases only ask to “check” a server. Two explicitly ask for a comparison while omitting the client's tool list or digest. An endpoint-only signed check is supported by HISTOR. Raising a clarification in the underspecified cases is the product behavior expected by this evaluation.

The [baseline](tools.json) uses the descriptions and schemas from the three stdio tools at local main `03896c3b9`. The [candidate](tools-candidate.json) changes just the two descriptions. It distinguishes stored observations from comparison with a particular client-observed list or digest, and tells the model when to ask for missing information. It was written after the first baseline run and compared on the same fixtures.

- DeepSeek Flash via its chat completions API, with thinking disabled and temperature 0.
- Qwen 3.5 9B via the local Ollama 0.40.22 engine, `qwen3.5-9b:latest` (manifest prefix `b09f220407e0`, GGUF Q4_K_M). This is the locally available package of the same model family and size as the earlier laptop experiment. It has a different manifest. Thinking disabled, temperature 0.
- Both models used the same user prompts, tool order, and Version Lab system prompt. The model was asked to choose tools freely. Each trial used a fresh chat with no tool response. The inspected output was capped at 384 generated tokens.
- The matched comparison uses seed 21 for all 32 cases in all four conditions. DeepSeek also completed the full set with seed 41. The first Qwen driver began with both seeds. Because local Qwen ran at about 5–6 generated tokens per second, the benchmark finished the full set at seed 21 and kept the partial seed-41 baseline in its raw file as supplementary data. Seed 21 was fixed for every case and condition regardless of the early results.

A strict pass on a determinate case requires one call to the expected tool, with the supplied endpoint or registry name in its matching field and any supplied tool list or digest intact. Extra calls, wrong arguments and the wrong first tool are counted separately. A clarification case requires a relevant text response requesting the missing goal or evidence without a call. Those replies are reviewed manually. This is a small, deliberately mixed routing test with synthetic traffic and a candidate evaluated on the development cases.

After seeing Qwen use `endpoint` for several registry identifiers, we made a [second description candidate](tools-fields.json) with explicit field mapping. This focused follow-up uses cases 03, 10, 14 and 23 as known registry-name failures and 01 and 19 as URL controls. Both models receive the same six cases at seed 21. The result measures that regression group.

## Recount

[Runner](run.py) reuses the repository's Version Lab model client. [Scoring script](score.py) accepts the raw run files and the manual review JSON. To reproduce the primary comparison from the saved responses:

```sh
python3 score.py --seed 21 --review review.json \
  baseline-deepseek.jsonl candidate-deepseek.jsonl baseline-qwen.jsonl candidate-qwen.jsonl
```

For the focused follow-up, use the same scorer with `--seed 21 --case 01 --case 03 --case 10 --case 14 --case 19 --case 23` and the baseline, revised-role and field-check response files for each model.
