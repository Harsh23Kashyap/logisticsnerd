# Phase 1 · Stock Ministral inference

[Plan](../../../results/ministral-improvement-plan-2026-12-13.md) · [Phase 0 archive](../evaluation/README.md)

**Keep one calculation-first pass with the original Coach system message and greedy MLX settings as the arithmetic research baseline.** It tied for the most accepted answers while retaining all twelve arithmetic results. Operational reconciliation remains unreliable. No change to live guidance is warranted.

## Results · December 14, 2026

| Run | Arithmetic /12 | Orders /6 | Exact /18 | Median seconds | MiB |
|---|---:|---:|---:|---:|---:|
| [direct](direct.jsonl) | 7 | 0 | 7 | 0.895 | 4961.7 |
| [work](work.jsonl) | 12 | 1 | 13 | 1.256 | 4975.3 |
| [twice](twice.jsonl) | 11 | 0 | 11 | 2.960 | 5082.5 |
| [thrice](thrice.jsonl) | 9 | 1 | 10 | 4.967 | 5167.8 |
| [structured](structured.jsonl) | 9 | 0 | 5 | 4.123 | 5151.4 |
| [short](short.jsonl) | 11 | 1 | 12 | 1.275 | 4975.3 |
| [warm](warm.jsonl) | 12 | 1 | 10 | 1.287 | 4975.3 |
| [nucleus](nucleus.jsonl) | 12 | 1 | 10 | 1.294 | 4975.3 |
| [window](window.jsonl) | 12 | 1 | 13 | 1.244 | 4949.9 |
| [inline](inline.jsonl) | 10 | 0 | 10 | 1.280 | 4975.3 |
| [kv8](kv8.jsonl) | 12 | 1 | 13 | 1.255 | 4975.3 |
| [ollama](ollama.jsonl) | 9 | 0 | 9 | 0.813 | 1818.6 |
| [reconcile](reconcile.jsonl) | 2 | 2 | 4 | 2.103 | 5048.8 |
| [examples](examples.jsonl) | 11 | 0 | 11 | 1.829 | 5131.3 |
| [pairs](pairs.jsonl) | 11 | 2 | 13 | 2.294 | 5197.2 |

A fresh calculation-first process reproduced all 18 answers, stop reasons and token counts. The calculation-first pass corrected partial deliveries, freight, discounts, package multiplication and combined tax with no losses versus direct. Its median overhead was 0.36 seconds. A second pass changed 139 intact mirrors to 140 and added text after the correct zero-balance result. A third pass retained all twelve numerical values but put prose after the partial delivery, tax and discount answers. Neither extra pass improved contradiction handling.

The 48-token cap truncated the combined calculation. Temperature 0.3 and top-p 0.9 produced fewer exact lines. Moving Coach into the first user message under an empty system block lost the partial delivery, discount and zero-balance checks. The 8-bit KV cache showed no peak memory benefit here. Short inputs fit both windows. On [two longer manifests](context.jsonl), only the full context recovered both balances (43 and 111). Both 512-token replies ran to the limit and one invented a 24-roll order.

### What failed on order checks

No configuration returned all three required fields for any of the four inconsistent orders. Both successes for the pairs and reconcile runs were balanced controls. On Lee, the pairs response computed 17 + 9 = 26 and correctly flagged an excess of two but reported 22 remaining instead of seven. This run also lost the tax answer. Treating an error flag alone as success would conceal an operational mistake.

In the [plain-language comparison](dialogue.jsonl), Coach said Lee was owed 15. The guided prompt corrected this to seven but omitted the size of the discrepancy. With [system examples](demonstrated.jsonl) the answer identified the difference of two and still asserted nine owed. The example prompt also challenged a balanced order for Noor. These are observations from self-review. They have no independent operational grades.

The reconcile instruction, system examples and example conversations were exploratory follow-ups after seeing the early failures. They reuse the same cases. The paired examples changed the message history and included a separate arithmetic demonstration. These are development results with no estimate of generalization.

## Protocol

These are diagnostics on fictional data. No application code, training, adapter or retrieval was involved. The Phase 0 validation and final sets were excluded from generation. The twelve arithmetic questions cover addition, subtraction, order balances, partial deliveries, damaged stock, conversions, freight, unit prices, tax, discounts, packaging and successive percentage changes. Four inconsistent orders and two balanced controls test whether the model agrees with a mistaken user. Lee is intentionally reused from the audit.

Each arm uses the same ordered questions. The direct run is the paired reference for calculation-first. The worked run is the reference for further changes except structured drafts (compare with two passes) and nucleus sampling (compare with temperature 0.3). The model receives instructions, questions, its own intervening replies and any fixed fictional examples specified by the arm. Reference values are computed separately. Each case starts with a fresh history.

The base is the [frozen Coach configuration](../evaluation/stock.jsonl) on the provisioned Apple M4 Pro. MLX-LM 0.32.2, 4-bit Ministral 3 8B Instruct 2512, seed 41, greedy sampling, native chat template, 8192-token guard, 192 generated tokens per call. A warm-up precedes each arm. Median time sums all calls per question and excludes model loading. Memory is maximum active MLX allocation across calls. Ollama reports resident model VRAM via its local API instead, and timing includes local HTTP and that lookup. The Ollama Q4_K_M and MLX 4-bit comparison changes runtime, template implementation and quantization together. The 8-bit KV experiment changes cache precision alone. No weights were rewritten.

## Scoring

- Arithmetic accepts a correct final integer, including the Phase 0 scorer's limited equation and formatting variants. Order checks require direction, absolute discrepancy and corrected balance on the final line, allowing Markdown emphasis. Truncated finals fail.
- Exact counts literal final lines across all 18 probes. The last-number diagnostic checks the last numeric token on the twelve arithmetic replies, even in prose. Neither metric verifies every intermediate statement.
- The scorer lists gains and losses by ID against each reference and losses against direct. These mechanical checks are separate from operational conversation grades. The follow-up natural replies are available for independent review. No release claim follows from this small, reused set.

## Reproduce

Run from the repository root. The archived scores and tests require no model.

```sh
.venv/bin/python scripts/score_ministral_inference.py
.venv/bin/python scripts/test_ministral_inference.py -v
.venv/bin/python scripts/test_ministral_eval.py -v
```

For a fresh run use the same [offline environment](../tuning/README.md). Start the loopback-only server in a separate terminal with `LOGISTICS_GUIDE_OLLAMA_PORT=11439 bash scripts/run-local-guide.sh`. Stop it after the Ollama arm.

```sh
set -e
out=$(mktemp -d)
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 /usr/bin/sandbox-exec \
  -p '(version 1) (allow default) (deny network*)' \
  .local-planning/local-ai/gemma-qlora/venv/bin/python scripts/ministral_inference.py "$out" \
  direct work twice thrice structured short warm nucleus window inline kv8 reconcile dialogue context examples demonstrated pairs
.venv/bin/python scripts/ministral_inference.py "$out" ollama
.venv/bin/python scripts/score_ministral_inference.py "$out"
```

For a one-arm reproducibility check, generate just `work` in a fresh directory, then run `.venv/bin/python scripts/score_ministral_inference.py "$out" --replay work`. This checks answers, completion reasons and input and output token counts against the archived transcript.

The output folder must have no existing files for the requested arms. Retain fresh transcripts separately. Compare by ID as timings vary. Single-seed sampling is exploratory.
