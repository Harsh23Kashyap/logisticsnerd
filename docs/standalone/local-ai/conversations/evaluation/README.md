# Phase 0 · Ministral evaluation

[Roadmap](../../../results/ministral-improvement-plan-2026-12-13.md) · [Original audit](../../../results/ministral-conversations-2026-12-13.md) · [Controlled adapter trial](../tuning/README.md)

The first development run on December 14, 2026 produced **9 usable replies in 18 turns** under the [initial review](review.json). A second offline MLX process reproduced all 18 answers and stop reasons. Elapsed times differ. The two numerical tasks produced one correct final value and zero exact integer replies. These are pilot results from one assessor. Independent grading is still needed for release evidence.

## Partition rules

| Partition | Conversations | Use |
| --- | ---: | --- |
| [Training](../tuning/train.json) | 24 | Existing conversational adapter examples only |
| [Validation](validation.json) | 5 | Reserved for checkpoint selection |
| [Development](development.json) | 11 | Repeatable experiments, one scenario per roadmap category |
| [Final](final.json) | 11 | Consumed on December 15 in [Phase 4.1](../evaluation-v2/protocol.md). Diagnostic use only |

The original 54 audited turns, 15 transfer questions and numerical probes remain diagnostic. Never count them as fresh. The 850 conversations in the roadmap are a longer-term target. The holdout is visible in Git. Keep it out of training, prompts and retrieval. Replace it for future claims after opening results.

Each category maps scenario families to ordered turns. A turn contains a question, an assessor criterion and optionally an integer target. Only questions and prior model replies accompany Coach. Group paraphrases, renamed entities and changed quantities under one family before partitioning. Review the underlying task and required decision manually. The checker rejects reused family IDs and cross-split token overlap of 80% or more after normalizing digits and case. It also checks historical questions and training examples. Lexical overlap cannot rule out all semantic duplicates.

[freeze.json](freeze.json) pins the 38 original conversation files, the audit report and five pilot artifacts. Keep these files unchanged. Put revised datasets, reviews and baselines in a new version with a separate manifest. Use the existing [knowledge file](../../knowledge.3.json) to verify the Items and quote criteria.

## Reproduce from the repository root

The first five commands need no GPU. The legacy comparison should show 25/54 versus 26/54 with nine gains and eight losses, plus two separate transfer losses. It now prints the IDs and reasons for each loss.

```sh
node scripts/check-ministral-run.mjs
.venv/bin/python scripts/score-ministral-chat.py
.venv/bin/python scripts/score_ministral_adapter.py
.venv/bin/python scripts/ministral_eval.py check
.venv/bin/python scripts/test_ministral_eval.py -v
```

Use the provisioned [offline Mac environment](../tuning/README.md) for a fresh stock replay. This runner only generates development replies. It checks the local model shards, runtime tokenizer files and MLX-LM version against the [frozen transcript](stock.jsonl). It uses seed 41, greedy decoding, full history, an 8192-token context guard and 192 output tokens.

```sh
out=$(mktemp -d)
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 /usr/bin/sandbox-exec \
  -p '(version 1) (allow default) (deny network*)' \
  .local-planning/local-ai/gemma-qlora/venv/bin/python scripts/ministral_eval.py run "$out/stock.jsonl"
.venv/bin/python scripts/ministral_eval.py compare "$out/stock.jsonl"
```

## Review a new experiment

Save the same JSONL schema and ordered prompts. Declare exactly one changed setting with `--change` when applicable. Omit the flag for matched replays. Keep the candidate, command, code revision, both reviews and comparison together. Only an unchanged replay can reuse the original assessment.

```sh
.venv/bin/python scripts/ministral_eval.py packet candidate.jsonl --change prompt > packet.json
.venv/bin/python scripts/ministral_eval.py compare candidate.jsonl --change prompt \
  --reviews first.json second.json > comparison.json
```

Give separate copies of the configuration-free packet to two reviewers. Each enters a distinct reviewer name and fills every score with `ok` or a concrete failure reason. Grade in order against the rubric and the supplied facts. Reject unsupported claims, unsafe actions, wrong roles, omissions, contradictions and truncation. Check the calculation and units even when the final value matches. Resolve disagreements against evidence and retain original assessments. The tool checks names and hashes, but cannot authenticate reviewer independence.

Read the per-turn regression reasons and numerical losses even when the total improves. A correct final number can still fail the requested format. Reassess the provisional stock grades independently before using the comparison for release decisions.
