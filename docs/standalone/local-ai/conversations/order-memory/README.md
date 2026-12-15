# Phases 2 and 2.1 · Structured order memory

[Roadmap](../../../results/ministral-improvement-plan-2026-12-13.md) · [Audited conversation](../memory-received.json) · [Paired replies](paired.jsonl)

## Local guide

With the local database URL, business key, actor reference and API token configured, the guide remembers structured orders across browser sessions. Use the same browser profile, origin (including port), database, business, actor and workspace page. The browser saves an encrypted snapshot of the reported orders, movements, correction fields and active order. The local server authenticates and decrypts it using a key derived from the API token and the workspace and page identity. It applies only the new message. There is no server-side order store, synchronization between devices or database migration.

**Shared computers** — Anyone using this browser profile with the same local workspace can recall these orders. Open **More tools → Clear conversation → Clear chat** to erase remembered orders across all three pages for this workspace and actor, even in a new chat. This also removes this tab’s transcript and draft. Other open tabs retain their visible transcripts. Clearing site data removes local snapshots. Changing the API token invalidates old snapshots. Clear chat to start over if the guide cannot restore one.

The snapshot retains up to 40 orders and 16,000 bytes per page. Older whole orders can expire as new orders arrive. Transcripts and drafts remain tab-only. With incomplete local configuration or blocked storage, the guide falls back to the existing in-tab history (40 turns, 16 KiB of older questions per request). Hosted chat remains session-only.

The local guide shows the reported quantities directly for recognized updates and balance questions. Relevant follow-ups can pass a compact sender, recipient, item, balance, status and evidence summary to the existing topic selector. Its output remains restricted to guide selection. No new free-form AI reply or record access is enabled in hosted chat.

| Try one statement at a time | Effect |
| --- | --- |
| Ana ordered 13 white cups. | Record the customer and item. Sent quantity is unknown. |
| I sent five to Ana. | Record five sent, eight remaining. |
| Actually six. | Replace the last movement, retaining five as the previous value. |
| What is a backorder? | Answer the new topic without changing the order. |
| What if I send two more? | Preview five remaining. Seven still remain now. |
| I ordered 26 red cups from Factory A. Eleven arrived. | Start an independent incoming order. |
| Four more arrived. | Add a second receipt. |
| Sorry, the original delivery was ten. | Edit only the first receipt. Fourteen received, twelve remaining. |
| Sum up both. | Report the incoming and outgoing balances separately. |

### Boundaries

- Recognition uses a small English grammar. Use whole numbers in digits or words from zero to nineteen, short names and one order or movement at a time. Indicate additional movements with “more”. Keep the order and updates within the retained history. Older context can expire.
- Unclear matches and possible repeats can trigger clarification. Give the name and item again. Arbitrary paraphrases, compound messages, cancellations and unit conversions are outside this grammar. Review the displayed figures before relying on them.
- A claim such as “PO 19 line 4: ordered 26 cups. Received 11.” can be compared to the selected receipt line when both identifiers match. The existing read path supplies current ordered and received counts. Unknown quantities are left unknown. Shipment records lack comparable order totals. Chat statements never authorize actions, change the database or override recorded quantities.
- Record-bound and expired exchanges, reviews and model answers are excluded from state. The ordinary conversation already lives in this tab's session storage. Keep confidential data out of chat.

## Development experiment

The [runner](../../../../../scripts/ministral_memory.py) uses the frozen stock MLX settings and the application’s JavaScript memory code. It compares full conversation history against state-based reporting on nine audited turns and a five-turn interruption. The state-based variant processes each user turn in the reducer. For a balance, the model receives only the resulting current state and a reporting instruction. It gets the original question for unrelated topics. This also changes the prompt and history, so the comparison measures the whole approach. These familiar cases cannot establish generalization.

On December 14, 2026 the history control reproduced all nine archived MLX replies, stop reasons and token counts. Ten turns across both conversations had known balances. The expected numbers appeared in 9/10 control replies and 10/10 memory replies. The gain was mixed.7, where the control lost Ana’s order. No number-presence checks regressed. In the final memory run I also checked that the 12 red cups were due from the factory and seven white cups were due to Ana, including after the interruption. The summary used the awkward word “Owning” for the outgoing balance. The unknown count prompted a question.

The automated measure checks for numbers, so a reply containing contradictory claims could pass it. Direction and wording were self-reviewed only. Treat this as a diagnostic, with no independent release grade. The local app displays reported facts directly.

The earlier transcripts document why the presentation changed.

- [History plus state](initial.jsonl) counted the second delivery twice, then forgot it after a correction.
- [Latest snapshot](snapshot.jsonl) restored the balance but repeated superseded figures and carried stale quantities into definitions.
- [Compact totals](compact.jsonl) reversed who owed whom on the customer recall.
- [Explicit roles plus original message](direction.jsonl) re-applied movements that the state already included.
- [Balance-only request](balances.jsonl) preserved amounts and direction but introduced unsubstantiated payment and record claims. The next reporting prompt named physical units, sender and destination.
- [Shipping wording](shipping.jsonl) confused the party responsible for sending incoming goods. The last run labels incoming suppliers and outgoing customers separately.

These exploratory files retain their original configurations and outputs. The checker replays the final paired run against the current reducer. No validation or final holdout prompts were sent to the model.

## Phase 2.1 verification · December 14, 2026

The four-session browser test recovered seven white cups due to Ana and twelve red cups due from Factory A after correcting the first receipt. A hypothetical shipment left the saved count unchanged. Clearing chat in a new session removed the saved snapshot. The hosted walkthrough sent no chat requests outside the browser.

A fresh offline stock run restored encrypted memory between turns. All 28 replies across the two arms matched the [Phase 2 archive](paired.jsonl) in text, state, stop reason and token counts. The expected quantities appeared on 10/10 memory turns and 9/10 history turns. This verifies continuity on the existing examples. It does not measure generalization.

## Checks from the repository root

```sh
npm test
npm run test:knowledge
npm run build:production
npm run test:hosting
npm run test:guide
.venv/bin/python scripts/ministral_memory.py --check
```

The browser walkthrough runs against a disposable database. It closes four browser contexts in sequence, carrying only durable browser state between them. It tests corrections, hypothetical changes, omission of drafts and removal from an empty chat. The memory checker also encrypts and restores the order state between turns and compares each result to replaying the entire conversation. The original Phase 2 transcript and hashes remain frozen. For a fresh comparison on the provisioned Mac, use a new output file.

```sh
out=$(mktemp -d)
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 /usr/bin/sandbox-exec \
  -p '(version 1) (allow default) (deny network*)' \
  .local-planning/local-ai/gemma-qlora/venv/bin/python scripts/ministral_memory.py "$out/paired.jsonl"
```
