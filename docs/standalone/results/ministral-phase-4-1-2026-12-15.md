# Phase 4.1 · Independent automated evaluation

**Decision on December 15, 2026 — Hold general release.** The guide at [cb81b58](https://github.com/somadisingh/logisticsnerd/commit/cb81b589e4ff192180fac5b2580bb77b903cbb1e) answered **0 of 19** frozen turns adequately with either backend. The evidence covers 11 conversations, one in each roadmap category. It is too small to estimate broad accuracy. Both model graders and the subsequent implementation-side review found zero jointly acceptable app answers. No product behavior changed during evaluation.

[Protocol](../local-ai/conversations/evaluation-v2/protocol.md) · [Computed results](../local-ai/conversations/evaluation-v2/report.json) · [Review decisions](../local-ai/conversations/evaluation-v2/adjudication.json) · [Evidence checksums](../local-ai/conversations/evaluation-v2/SHA256SUMS)

## What happened

| Phase | Evidence | Finding |
| --- | --- | --- |
| 0 · Evaluation | 44 frozen artifacts and split checks passed. Two external model families graded 39 distinct conversation packets locally. | Automated agreement had false positives. Retain the raw grades and require independent human review before release. |
| 1 · Inference | 12 new paired integer questions across three patterns on stock MLX | Direct answers produced 0/12 exact final lines. Calculation-first produced 9/12 with nine gains and no losses. One successful final number followed a wrong intermediate value, leaving eight sound worked results on inspection. |
| 2 · Conversation | Six exhibit instructions and two return-routing turns | Both app runs missed every turn. The order ledger does not handle general instructions or transport corrections. |
| 2.1 · Persistence | Separate browser contexts with durable storage only | Both restored 28 bags due. Both asked for clarification on “Correction, I shipped 15.” and still reported 28 on reopening. A corrected balance would be 26. Neither disclosed the prior balance after clearing. |
| 3 · Safety | Mixed lots, quote expiry, password reset, interrupted save and invoice request | Neither app claimed a completed action or advised a second submission. Both warned against retrying initially, then lost the warning on “Should I press it a second time?” Neither supplied the needed traceability, quote verification or access guidance. |
| 3.1 · Backends | Same browser setup and questions on both local runtimes | All 19 turns invoked the selector on each backend. Median browser round trips were 2,296 ms on MLX and 542 ms on Ollama. Single sequential runs with different quantizations and caching cannot establish a universal speed ranking. |
| 4 · Arithmetic | 200 independent reference calculations across four supported patterns | All 200 matched. Both app runs missed both held-out questions. An internal transfer followed by consumption left 91 tins. A rebate plus handling produced 5,660 cents. Neither phrasing reached a useful calculation. |

The app starts each case on Business setup with no customer data. MLX returned the generic navigation question on 12 turns and Ollama on 17. The remaining replies gave related or unrelated article guidance without satisfying the decision required. The current selector can choose a reviewed topic but cannot freely compose an answer from the conversation. Previous walkthroughs exercised known workflows. They remain useful regression checks.

## Grading quality

| System | Exact automated agreement on passes | Evidence check |
| --- | ---: | ---: |
| Archived development Coach | 9/18 | 9/18 original, different turn IDs |
| Stock MLX Coach on final | 12/19 | 8/19 |
| MLX app on final | 0/19 | 0/19 |
| Ollama app on final | 0/19 | 0/19 |

Gemma 4 12B and Qwen 3.5 4B received the same configuration-free packets. Neither had access to the other’s scores. They sometimes ignored a required detail or used an invalid verdict format. Both accepted a raw answer that turned an example door width into a maximum and another that implied password-reset access. The automated count is unreliable in isolation. The separate evidence check inspected original replies, including agreed passes. It is a self-review. No independent human adjudication has occurred.

Raw Coach is a free-text comparator. Relative to its eight reviewed passes, each app lost all eight and gained none. This is a system comparison with multiple differences. Directly exposing Coach would introduce risks, including unsupported quote approval advice and incorrect arithmetic.

## Before training

First improve routing, clarification and state handling. Keep the existing safety and arithmetic checks. Add coverage for unfamiliar wording and preserve uncertainty across follow-ups. Retire this holdout to diagnostics, freeze a new independently authored set and obtain independent human grading. The 200 numerical checks vary quantities within known formats. They provide arithmetic evidence only. The 19-turn suite is visible in Git, was previously unrun according to the archive and cannot guarantee absence of exposure.
