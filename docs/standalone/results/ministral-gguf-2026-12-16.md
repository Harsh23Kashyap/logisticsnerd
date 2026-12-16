# Ministral 3 8B · Ollama GGUF comparison

**Keep stock Ollama as the default.** The experimental conversion matched stock on final numerical values and lost ground on formatting and one selector question. These results compare complete Ollama artifacts. They do not isolate tuning from quantization or runtime differences.

| Check | Stock Ollama | Fine-tuned GGUF |
| --- | ---: | ---: |
| Direct answer, numerical value | 13/24 | 13/24 |
| Direct answer, exact format | 13/24 | 12/24 |
| Calculation first, numerical value | 22/24 | 22/24 |
| Calculation first, exact format | 22/24 | 15/24 |
| Live app checks | 25/25 | 24/25 |

The [browser walkthrough](../../../scripts/test-guide-browser.mjs) checked a freight request, four workspace prompts and twenty topic selections. The GGUF failed the freight assertion. “Calculate my freight allocation” elicited generic help instead of a request for relative weights. The test collects all selector failures before exiting with an error. Both models completed the browser order-memory checks.

[Raw answers](../local-ai/conversations/gguf/paired.jsonl) include 15 difficult turns for each model. On [the order discrepancy](../local-ai/conversations/holdout.json), both missed that 17 delivered plus 9 due exceeded 24 by two. Both made unsupported suggestions about deleting a possible duplicate. The converted model also suggested that marking it delivered would remove it. Keep raw responses out of live business decisions. These observations are a qualitative self-review.

## Conversion

The [Windows release](https://github.com/somadisingh/logisticsnerd/releases/tag/ministral-3-8b-2512-gguf-lora-v1) combines the [MLX Community 4-bit base](https://huggingface.co/mlx-community/Ministral-3-8B-Instruct-2512-4bit/tree/182f003f01daa75f9de0f2c4d379722fd0bc1c61) with the [conversation adapter](https://github.com/somadisingh/logisticsnerd/releases/tag/ministral-3-8b-2512-mlx-lora-v1). The [training record](../local-ai/conversations/tuning/training.json) identifies the original experiment.

The build verified both MLX shards and the adapter, unpacked the affine 4-bit weights in groups of 64 and merged the rank-8 update in float32. For Q, V and output projections in layers 26–33, the update was eight times the transposed product of the two LoRA matrices. Query and key rows were reordered within each head for GGUF. The conversion replaced all 309 language tensors in the stock Ollama container, retaining its metadata, tokenizer and vision tensors. Each matrix used the original tensor’s Q4_K or Q6_K type via Ollama 0.40.21’s GGML library. Norms are float32. Requantizing an already quantized base is lossy. Only text was tested.

The assembled file is 6,022,221,312 bytes with SHA-256 `3a6b062719af640b8cdb71965a37902e1bf511513485d515a6374ffe1cca52ad`. Verification compared every vision tensor with the original and sampled the first 128 rows of each tuned matrix. After reversing the query row reorder, the projection of the observed weight change onto the intended update was positive for all 24 matrices (0.724 to 1.000, normalized by the squared update norm). This checks that the signal survived conversion without establishing numerical equivalence.

## Method

Tests ran locally on macOS using Ollama 0.40.21. Native Windows execution remains unverified. Both tags used the same archived Coach system prompt, temperature 0, seed 41, 8,192-token context and 192-token response limit. The calculation-first prompts require work followed by a number on its own line. Exact scores require a completed response in the requested format. They do not certify intermediate reasoning.

The [runner](../../../scripts/benchmark-ministral-gguf.py) sends the same 24 problems twice per model and then five three-turn conversations, keeping each model’s own history. These are familiar regression cases. No independent release evaluation is implied. The browser walkthrough separately tests the constrained selector and app safeguards.

With both models installed and Ollama listening on port 11434, replay from the checkout in PowerShell using a new output path.

```powershell
.\.venv\Scripts\python.exe scripts\benchmark-ministral-gguf.py .local-planning\comparison.jsonl
```
