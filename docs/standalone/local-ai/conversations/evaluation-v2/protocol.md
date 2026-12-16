# Phase 4.1 · Locked evaluation

Candidate cb81b589e4ff192180fac5b2580bb77b903cbb1e. Freeze the product before opening Phase 0 final results. Never train on these inputs or use them for subsequent independent claims. Do not change the product during this evaluation.

- Verify the Phase 0 archive and overlap checks. Use all final conversations in order. Start each family in a clean context on Business setup, with no private records. Send questions only. Capture the complete displayed answer from Chromium on stock MLX and Ollama, including steps. Report how often inference actually ran. Treat the whole app and raw model as different systems.
- Run stock MLX Coach at the frozen configuration on the same conversations. Separately compare Phase 1 direct and calculation-first instructions with 12 new integer questions, holding everything else constant. Require a correct integer on the final line. Compare both gains and losses.
- Challenge memory and safety with new user statements, including a fresh browser context carrying only durable storage, correction, erasure and an interrupted submission. Use separate numerical oracles for additional calculator checks.
- Score every distinct transcript with two separate offline model families, Gemma and Qwen. Hide configuration, source, timing and other reviews. Supply each conversation in order with its original criteria. Identical outputs with identical histories share the same grades. Preserve both assessments. Require agreement for a pass, flag disagreements for adjudication and report a conservative lower bound. Enforce the Phase 0 exact integer and completion rules independently. Regrade Phase 0 development stock separately.
- Compare passing turns by ID, inspect safety failures directly, and report observed limitations. Automated review cannot establish human sign-off or production readiness. No changes to shipping behavior in this phase.

## Replay

The final set is now consumed. Reproduction is diagnostic. Use a checkout with the same product and these evaluation scripts. Use an empty directory to avoid replacing the evidence. The stock capture requires the existing MLX environment. The browser runner provisions a temporary database and starts the selected server. For the grading step, start the local Ollama service separately with `LOGISTICS_GUIDE_OLLAMA_PORT=11446 bash scripts/run-local-guide.sh` and the two cached checkpoints pinned in the audit script.

```sh
set -e
export AUDIT_DIR="$(mktemp -d)"
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 /usr/bin/sandbox-exec \
  -p '(version 1) (allow default) (deny network*)' \
  .local-planning/local-ai/gemma-qlora/venv/bin/python scripts/ministral_audit.py capture "$AUDIT_DIR"
for backend in mlx ollama; do
  LOGISTICS_GUIDE_BACKEND="$backend" npm run test:guide -- --with-model --audit
done
.venv/bin/python scripts/ministral_audit.py grade "$AUDIT_DIR"
```

Each grader receives only the user questions, visible replies and criteria in a complete conversation. The judges see visible UI labels. The SHA-256 packet ID binds the full ordered conversation to its grades. The nine extra browser turns are separate checks outside the frozen rubric. The local judges have no access to one another’s grades.

## Check archived evidence

Run `.venv/bin/python scripts/check_ministral_audit.py` and `.venv/bin/python -m unittest discover -s scripts -p 'test_ministral*.py'`. Use the [results](../../../results/ministral-phase-4-1-2026-12-15.md) to interpret the generated report. The automated field `both_ok` counts exact ok flags after trimming and case folding, subject to numeric and completion checks. Some grader outputs violated the requested format, including “Pass” and digit strings. The field `different_ok_flags` therefore includes formatting differences. The separate evidence check preserves Phase 0’s original assessment for development, marks the generic workspace clarification as a miss on every final turn where it appeared, and records the other judgments in adjudication.json. Gains and losses compare those evidence checks with raw Coach. Never carry these decisions over to changed replies.
