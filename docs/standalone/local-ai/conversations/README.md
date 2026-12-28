# Direct Ministral conversation tests

These are experiments with fictional data. They run separately from the app. No UI, API token, production data, topic selector, article retrieval, calculator, action handler or built-in answer is used. Only the system prompt and chat messages go to Ollama. The second entry for each question is a scoring criterion. It stays outside the model request.

## Reproduce

Use the provisioned Mac model cache. Start the loopback-only runner in one terminal at the repository root.

```sh
LOGISTICS_GUIDE_OLLAMA_PORT=11439 bash scripts/run-local-guide.sh
```

Run the following in another terminal. The benchmark opens each output exclusively. Keep fresh runs separate from the reviewed files. Stop the local runner with Ctrl+C when finished.

```sh
set -e
out=$(mktemp -d)
for variant in baseline brief coach advisor; do
    .venv/bin/python scripts/benchmark-ministral-chat.py "$variant" "$out/$variant.jsonl"
done
for variant in baseline coach advisor; do
    .venv/bin/python scripts/benchmark-ministral-chat.py "$variant" "$out/$variant-holdout.jsonl" --suite holdout
done
.venv/bin/python scripts/benchmark-ministral-chat.py coach "$out/memory-full.jsonl" --suite memory
.venv/bin/python scripts/benchmark-ministral-chat.py coach "$out/memory-short.jsonl" --suite memory --last-pair
.venv/bin/python scripts/benchmark-ministral-chat.py advisor "$out/advisor-memory.jsonl" --suite memory
.venv/bin/python scripts/benchmark-ministral-chat.py baseline "$out/long.jsonl" --limit 512 --case unclear --case retry --case limits
```

## Read the evidence

Each JSONL starts with runtime, model digest, prompt and generation options. Each later line contains the user message, the criterion, the raw assistant reply, elapsed seconds including any model load, generated tokens and stop reason. A conversation starts from scratch. Later turns see their own run's prior replies. Only the memory-short run reduces this to the previous pair. Earlier headers without a history field use full history. No outputs were retried or edited for quality.

Run `.venv/bin/python scripts/score-ministral-chat.py` to verify the saved transcripts and recompute the table. This checks the file hashes and matches turn IDs, questions and criteria to the case files. It does not evaluate new text. Read new runs in conversation order and grade each turn independently against its criterion, including errors introduced by previous replies. Use fresh scenarios for further tuning.

The notes in [review.json](review.json) are manual judgments by the coding assistant, not an independent or blind evaluation. Each array follows the turn order. An `ok` means the visible content addressed the criterion without a material error. A response must also finish normally to count as usable. An invented control, false claim of access, consequential arithmetic or role error, unsupported operational change or missing key condition fails the turn. A correct calculation in a wrong instruction still fails. Wording and length alone do not fail a completed answer. Follow-ups are turns after the first. A conversation passes only if every turn passes. Median word counts use whitespace splitting. Timings describe this machine and run order only.

## Audit and corrected memory test

The [revised report](../../results/ministral-conversations-2026-12-13.md) uses the amendments and replaces the three memory runs. The original sixth question describes shipment without confirming receipt. The revised question confirms arrival. The old transcripts and grades are unchanged. Recompute both versions offline from the repository root.

```sh
node scripts/check-ministral-run.mjs
.venv/bin/python scripts/score-ministral-chat.py --original
.venv/bin/python scripts/score-ministral-chat.py
```

The Node checker compares the saved evidence and independently checks the counts. Pass `--details` for the second model's disagreements with the original grades. The runtime extract stores the source log fingerprint and ordered triples of generated tokens, HTTP status and elapsed milliseconds. It omits environment information. The equation check covers a limited set of explicit expressions. It cannot detect all errors in prose, shipment direction or units.

To repeat the audit with the local runner active, use a fresh directory. The optional second review requires a cached Gemma 4 12B. It receives only the fictional transcripts and criteria. Review grades separately before comparing results. The saved grades apply only to the hashed transcripts.

```sh
out=$(mktemp -d)
node scripts/audit-ministral.mjs replay "$out/replay.jsonl"
.venv/bin/python scripts/benchmark-ministral-chat.py coach "$out/received-full.jsonl" --suite memory-received
.venv/bin/python scripts/benchmark-ministral-chat.py coach "$out/received-short.jsonl" --suite memory-received --last-pair
.venv/bin/python scripts/benchmark-ministral-chat.py advisor "$out/received-advisor.jsonl" --suite memory-received
node scripts/audit-ministral.mjs review "$out/second-review.jsonl"
```
