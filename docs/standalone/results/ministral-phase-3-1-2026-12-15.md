# Phase 3.1 · Stock MLX and Ollama in the app

The managed launcher now prefers stock MLX on provisioned Apple Silicon Macs and falls back to Ollama when the MLX environment or weights are absent. Force a backend with `LOGISTICS_GUIDE_BACKEND`. If a configured backend fails integrity checks, fix its installation or explicitly select the other one. The experimental conversation adapter remains separate.

## Browser comparison

Each run used the same Apple Silicon Mac, disposable database workflow, questions, system prompts, answer schema, 8,192-token context limit, greedy decoding, 96-token output limit and Phase 3 validation. The MLX worker uses LLGuidance for constrained decoding. The runtimes have different quantization and native templates.

| Backend | App prompts | Topic selections | Median across 24 | Median app prompt | Median topic |
| --- | ---: | ---: | ---: | ---: | ---: |
| MLX 4-bit | 4/4 | 20/20 | 592 ms | 2,162 ms | 584 ms |
| Ollama Q4_K_M | 4/4 | 20/20 | 664 ms | 1,950 ms | 659 ms |

These are single-run browser round trips from composer input to parsed response, excluding service startup. The sample favors topic questions. Ollama was faster on the four workspace prompts. Both passed the same checks. The earlier free-text comparison measured a different task and cannot establish a quality advantage here.

MLX initially returned only a definition for a split-shipment how-to question. The shared renderer now uses the current workflow for that request even when the model selects explanation mode. The original browser assertions stayed in place. Caching the static lesson prefix reduced MLX's overall median from 5,055 ms. The cache excludes chat turns and workspace prompts.

## Reproduce

Follow [local setup](../../../README.md#local-setup), then run these separately.

```sh
LOGISTICS_GUIDE_BACKEND=mlx npm run test:guide -- --with-model
LOGISTICS_GUIDE_BACKEND=ollama npm run test:guide -- --with-model
```

Both walkthroughs also verified order recall, correction and erasure. The hosted walkthrough, production build, 538 Vitest tests, 14 Python tests, knowledge audit and eight hosting tests passed. The packaged adapter matched the [training record](../local-ai/conversations/tuning/training.json) and generated a reply offline. Independent evaluation remains pending.
