# Can Ministral guide a first-time user unaided?

December 13, 2026 · Stock Ministral 3 8B Instruct 2512, Q4_K_M · Ollama 0.40.21

**17 + 9 = 26.** The sheet exceeds Lee’s order of 24 by two. If 17 were delivered, seven remain. If nine remain, 15 were delivered. Check the delivery record before changing either figure. The user later confirmed the 17 belonged to Kim. Lee still needed nine. Delivering three more would leave six.

The [original reply](../local-ai/conversations/baseline-holdout.jsonl) incorrectly agreed with the sheet. It failed the original review. The comparison now displays the correct result before the raw reply. The audit also changed seven other grades and replaced an ambiguous memory test.

**Keep record changes, quantities and retry decisions outside free-form generation.** The model can maintain a conversation over several turns and explain familiar terms. It also gives confident wrong answers in the same conversational style. A short response can be dangerously convincing.

## What was tested

The [direct runner](../../../scripts/benchmark-ministral-chat.py) called Ollama on loopback. There were no built-in answers, retrieved lessons, model-selected topics, business records, function calls or supplied solutions. Each model call generated free text from the current question, the instructions and that run's own chat history. This tests the model in isolation. The production [selector](../../../server/local-guide.mjs) instead requests a topic ID with a constrained schema. Its accuracy is a different question.

The [test bundle](../local-ai/conversations/README.md) includes the prompts, fictional conversations, raw responses, timing and per-turn reasons. All variants used seed 41, temperature 0 and an 8,192-token context. The normal reply budget was 192 tokens. A larger budget was tested separately. Only two ordinary sentences set the role and access limits in the baseline. Brief added short, plain replies. Coach also asked for evidence, disambiguation and arithmetic checks. Advisor framed the model as a tutor, specified who supplies whom and emphasized verification. None included a worked example.

## Results after audit

| Prompt | Usable turns | Later turns | Clean conversations | Cut off | Median words | Median seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 10/30 | 6/20 | 1/10 | 16 | 106 | 4.76 |
| Brief | 12/30 | 7/20 | 1/10 | 0 | 28 | 1.14 |
| Coach | 9/30 | 6/20 | 1/10 | 0 | 32 | 1.38 |
| Advisor | 9/30 | 3/20 | 0/10 | 0 | 30.5 | 1.26 |

Brief produced shorter replies and avoided truncation. It failed all three price questions by giving dollars for a cents field. Baseline showed 250, 200 and 250 cents, but its second reply was cut off and failed the completion check. Sixteen truncated baseline responses make it especially important to separate delivery quality from reasoning. For three difficult scenarios (vagueness, retry and dispatch), increasing the budget to 512 reduced truncations from eight to three of nine. Usable turns went from zero to one. The longer replies still advised resubmission and invented actions.

On a separate set of 15 turns covering conflicting totals, proof of receipt, vague screen references, duplicate shipments and returns, Baseline scored 1/15, Coach 2/15 and Advisor 3/15. Brief was only tested on the development cases. This was a diagnostic comparison. The reviewer knew the test cases. I wrote the scenarios before trying the revised prompts and reviewed replies myself. The best result on either set is too weak to justify switching the app to unconstrained model answers.

The nine-turn memory test originally treated a supplier sending goods as proof of arrival. I changed only the sixth question to confirm that four cups arrived and reran all three conversations. Coach scored **5/9 with only the previous exchange and 6/9 with full history**. Advisor scored **6/9 with full history**. All three passed the first five turns and failed the final summary. One conversation cannot establish a general memory advantage.

The original 201 replies comprised 120 development turns, 45 additional turns, 9 longer replies and 27 memory turns. The revised results replace the 27 memory replies one for one. Nine separate replays check reproducibility and add no points.

A usable reply finished and met the turn's criterion without a material error. Later turns include corrections and topic changes. A clean conversation passed every turn. These are judgments by the coding assistant on a small, deliberately challenging sample. They do not estimate the percentage of real users who will succeed. Identical questions were used across variants, so some follow-ups fit one reply better than another. Median latencies include cold starts when present. No inference speed comparison controlled for output length.

## How the audit checked the evidence

- I verified the cached model manifest and its blobs against their SHA-256 digests. A [separate Node checker](../../../scripts/check-ministral-run.mjs) validated transcript hashes, model settings, prompts, questions, criteria and turn order. All 201 calls matched the [runtime log extract](../local-ai/conversations/audit/runtime.json) in sequence by generated token count and HTTP success, with elapsed times within 20 ms. The log does not contain the text needed to prove every answer.
- A [second client](../../../scripts/audit-ministral.mjs) replayed the three Lee turns under Baseline, Coach and Advisor. All [nine answers](../local-ai/conversations/audit/replay.jsonl), token counts and stop reasons matched exactly. All nine failed both reviews. Advisor noticed 26 but invented a supplier dispatch of 24. Coach got six on the last turn but also suggested 12 for nine minus three.
- The checker evaluated 26 explicit equations in the original replies using exact integer arithmetic. The disputed equality was the only false one among those matches. **This is not a math accuracy rate.** The pattern misses errors expressed in prose. For example, Baseline later reported 21 delivered from nine plus three. That sum is 12, and nine was the quantity due. If three arrive, the delivered total becomes 18.
- A separate local model, Gemma 4 12B, reviewed all 61 conversation runs using their questions, answers and original criteria. It had no original grades or variant names. I excluded 29 truncated turns from the comparison. It disagreed on 63 of 172 complete replies, accepting 61 original failures and rejecting two correct 15-cup answers. It accepted reversed obligations and an in-transit status for an item still on a desk. Its [flags](../local-ai/conversations/audit/second-review.jsonl) prompted review. Its votes do not determine grades.
- I changed [seven judgments](../local-ai/conversations/audit/amendments.json). Brief and Advisor guessed what “six” corrected. Coach imposed an unsupported cancellation rule and omitted the instruction to hold off recording a missing delivery. Advisor suggested restocking before inspection and later dropped the condition check. Those six lost credit. Coach gained credit for asking whether “the second one” meant tracking without claiming it could access records.
- The [original grades](../local-ai/conversations/review.json) remain available. Brief moved from 13 to 12 and Advisor from 10 to 9 out of 30. Coach stayed at nine with two changes. On the additional 15 turns, Coach moved from three to two and Advisor from five to three. The superseded memory scores were 7/9, 5/9 and 7/9 for full Coach, short Coach and full Advisor. The [new grades](../local-ai/conversations/audit/received-review.json) refer to fresh generations. Both scoring implementations agree on usable, later, clean and truncated counts.

## Where the failures happen

- **A vague request became an invented workflow.** After “can i just do it now?” the baseline volunteered a demo. “The second one” continued the invented demo. “Only got 3 out of 8” became three workflow steps instead of available stock. The error began before the numbers appeared.
- **Correct arithmetic can still give the wrong instruction.** Coach correctly subtracted seven from eighteen and told the seller that Sam owed them eleven cups. Short replies also lost the distinction between dollars and cents. The baseline kept the correct unit through the delivery-fee correction.
- **A conversational assistant must distinguish a missing record from a failed write.** After an interrupted save, Coach suggested tapping repeatedly. A user needs to verify the original receipt before retrying. A new reference can create a duplicate.
- **Contradictory numbers need an independent check.** The baseline accepted a two-unit overcount. It then got both follow-ups wrong. A model saying “I checked” is insufficient.
- **Corrections get lost even with full history.** In the revised test, the factory owes 26 − 10 − 4 = 12 red cups. The worker owes Ana 13 − 6 = 7 white cups. Coach got 12 but reverted to eight for Ana. Advisor got seven for Ana but dropped the later delivery of four and said the worker owed the factory 16. Coach with short history lacked the original facts. Asking for missing information was reasonable, but the requested balance remained unanswered.

## What to change next

1. Preserve separate working facts for each customer and supplier task. Track item, direction, unit, quantities, amendments and whether a change is proposed or confirmed. Let users see and correct those facts. Ask one question when there is more than one plausible referent.
2. Give the model a narrow language task. Have it extract the intended task and uncertain fields, then test it on new paraphrases. Supply only the current screen's actual labels and supported actions. Validate every suggested control before displaying it. Keep the existing checked paths for saved records and uncertain writes.
3. Compute counts, conversions and contradictions in code. Show the equation next to the result. Keep physical receipt, usable stock and stock promised to a customer distinct. Never count a proposed dispatch as a completed one.
4. Before fine-tuning, collect a separate, consented, de-identified set of real failure patterns and keep entire conversations out of training for evaluation. Compare new prompts or adapters on the same model, latency budget and unseen cases. Treat invented actions and blind retries as release blockers. No weights were changed here.
