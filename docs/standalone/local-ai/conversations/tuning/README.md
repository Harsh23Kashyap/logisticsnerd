# Ministral conversation adapter trial

[Findings and improvement plan](../../../results/ministral-improvement-plan-2026-12-13.md) · [Audited benchmark](../../../results/ministral-conversations-2026-12-13.md)

The local trial used the cached MLX checkpoint and the original Coach prompt. The model saw only the prompt, user questions and its own previous answers in the same conversation. The numeric questions were independent single turns. No built-in responses, retrieval, calculators, tools, guide selection or answer keys were supplied to either model.

## Verify the saved run

Run these commands at the repository root. No GPU is needed to check the evidence.

```sh
node scripts/check-ministral-run.mjs
.venv/bin/python scripts/score-ministral-chat.py
.venv/bin/python scripts/score_ministral_adapter.py
```

The third command checks the files against the reviewed hashes, seed and training schedule. It checks the prompt and evaluation questions for both arms and recomputes paired changes. The only model file in the research directory is a local adapter. The original weights are untouched. The repository evidence includes the training trace and adapter checksum. Model and adapter binaries remain outside version control.

## Repeat locally on the provisioned Mac

Use the previously prepared MLX environment and model described in the [local AI experiments](../../README.md). Choose a new directory each time. Each MLX process runs with network access denied.

```sh
set -e
out=$(mktemp -d .local-planning/local-ai/conversation-XXXXXXXX)
run_conversation_trial() {
  HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 /usr/bin/sandbox-exec \
    -p '(version 1) (allow default) (deny network*)' \
    .local-planning/local-ai/gemma-qlora/venv/bin/python -u scripts/ministral_conversation.py "$@"
}
run_conversation_trial stock "$out"
run_conversation_trial train "$out"
run_conversation_trial adapted "$out"
for mode in --numeric --work; do
  run_conversation_trial stock "$out" "$mode"
  run_conversation_trial adapted "$out" "$mode"
done
.venv/bin/python scripts/score_ministral_adapter.py "$out" --blind "$out/sides.json" > "$out/pairs.txt"
```

Review the pairs before opening the side assignments. A value of one puts the adapter on the left. Grade in conversation order against each criterion. Fail incomplete replies, wrong roles or quantities, unsupported business rules, invented controls or access, and unsafe actions. The saved [review](review.json) records the two reasons per turn in stock then adapter order. Those judgments apply only to the hashed transcripts. Regrade fresh runs. The scoring script prints a randomized comparison with `--blind` and checks the saved review by default.

The arithmetic checks use integer reference calculations. Strict scoring requires a bare integer for the direct request or a separate integer line after the calculation for the worked request. The secondary final-value check accepts the correct final number in an equation, Markdown emphasis or a cents label. It does not validate the preceding explanation. Review the raw outputs for contradictions. The calculation-first run was added after seeing direct-answer errors and reused the questions.
