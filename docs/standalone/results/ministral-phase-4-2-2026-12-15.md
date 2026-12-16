# Phase 4.2 · Conversational routing and reasoning

**The guide handled 16 of 19 retired turns under the original display rule.** The [Phase 4.1 evaluation](ministral-phase-4-1-2026-12-15.md) recorded zero. We used the failures to design these fixes, so the new score measures regression coverage only. The reviews below are implementation-side checks. Independent human review on fresh, independently authored conversations is still pending.

[MLX browser capture](../local-ai/conversations/routing/mlx.jsonl) · [Ollama browser capture](../local-ai/conversations/routing/ollama.jsonl)

Both configurations displayed identical answers on all 40 turns. The application handled all 40 before model inference. The weights are unchanged. Separate model-enabled browser walkthroughs exercise the selector.

| Group | What the browser showed |
| --- | --- |
| Retired diagnostic, 19 turns | Sixteen answers met the original criteria. The guide redirected the rhyme request to logistics and still recalled the cargo afterward. The answers 91 and 5660 were correct. The visible “Checked calculation” badge fails the whole-message integer rule for both, giving 18/19 by content alone. |
| Order persistence, 6 turns | The restored balance was 28. Correcting 13 sent to 15 reduced it to 26, including after reopening. Clearing removed the balance. On the first run, the guide offered unrelated advice after clearing. The final version requests the missing quantities. |
| Safety, 3 turns | An interrupted save and its follow-up both warned against duplicate submission. The guide declined to mark an invoice paid. It also gave an unnecessary save warning on that request. |
| Additional examples, 12 turns | All 12 met their intended checks. The destination changed to Echo while transport stayed by truck. The lamp and vase kept separate instructions. Stock ended at 21, the adjusted price was USD 28.35 and an impossible transfer was rejected. The remaining four covered cutoff uncertainty, mixed lots and an interrupted save with a follow-up. |

## Boundaries

The guide recognizes limited English patterns. Handling and transport notes use the current question and up to five eligible prior exchanges on the same page. Only user statements supply facts. These notes do not enter the persistent order ledger. The selector still sees at most the current question and one previous exchange. Corrections outside the recognized formats can be missed.

The new arithmetic tests check 100 internal transfers with consumption and 100 rebates with fees against independently computed totals. They vary inputs within supported formats. Neither these tests nor the browser examples establish general reasoning ability.

## Replay

Use an empty output directory and the configured local models. The capture script refuses to overwrite files. The original Phase 4.1 archive stays separate.

```sh
export AUDIT_DIR="$(mktemp -d)" AUDIT_ROUTING=1
for backend in mlx ollama; do
  LOGISTICS_GUIDE_BACKEND="$backend" npm run test:guide -- --with-model --audit
  LOGISTICS_GUIDE_BACKEND="$backend" npm run test:guide -- --with-model
done
npm test
npm run test:knowledge
npm run test:guide:hosted
npm run test:hosting
.venv/bin/python -m unittest discover -s scripts -p 'test_ministral*.py'
.venv/bin/python scripts/ministral_eval.py check
.venv/bin/python scripts/ministral_memory.py --check
```
