# Logistics knowledge and product guidance audit

December 12, 2026

## What a first-time user can ask

| Question | How the guide answers |
| --- | --- |
| Which purchase order is this receipt linked to? | In local Purchasing, select **Saved receipt** with the number under **Purchase progress**. The verifier reads all purchase orders linked to its saved lines. A separate **Selected receipt line** check identifies the purchase on the form. Neither a line nor progress totals prove a particular delivery was saved. |
| Where should I record the goods when they arrive? | Open **Purchasing → Receive a whole delivery**. Match the supplier document, choose the approved line, select the actual stock location and enter the count. Add a portion for a second location. |
| Can I ship the available units now and keep the rest pending? | Confirm that the customer accepts separate deliveries. Check **Available to plan** and include only the ready units in the first shipment. Plan the rest separately after reservation. LogisticsNerd does not create an automatic backorder document. |
| What is a backorder? | Explain the amount still owed. Show the example of six delivered and four outstanding. |
| What went wrong? | Use the current form and its actual validation result. In the walkthrough, the alert identified a missing name, six available supplier units and five available shipment units. |

The first three questions came from the review email. [Receiving and locations](https://www.odoo.com/slides/slide/inventory-basics-receive-and-store-stock-5316) and [shipping policy](https://www.odoo.com/slides/slide/shipping-policy-7346) supplied the scenarios. LogisticsNerd uses its own controls and inventory rules.

## Data changes

- Added 22 beginner topics to the first 42, including inventory, warehouse, demand, carrier, SKU, allocation, reservation and the distinction between a delivery note and a receipt number. The [64-topic library](../local-ai/logistics.1.json) stores stable IDs separately from the wording. Each entry has search phrases, a definition, an example and a further-reading link.
- Checked the titles and phrases both on their own and inside a definition question. The 536 checks include title and alias variants that overlap. The earlier lookup missed some names and matched parts of unrelated questions. Complete-term matching prevents a word like “receipt” from taking over a record lookup. A specific question about Reserved and Inbound uses the Purchasing meanings.
- Corrected the [workspace guide](../local-ai/knowledge.3.json) and the quote form together. Unit-priced quantities are capped by both price coverage and supplier capacity. Fixed totals still require the exact quantity. Purchase lines now show which quote they use. The quote table distinguishes a unit price from a total and displays the expiry and expected delivery. A dash in Required by indicates no recorded deadline.
- The current release has 25 guides and 106 source references. The earlier releases have 31 and 32 guides with 86 and 125 references. All 317 text anchors were found in their respective checkouts. This verifies the cited text exists. Product behavior is tested separately.
- The [active manifest](../local-ai/active-manifest.json) pins the guide and experiment data. The original benchmark manifest named a checksum for src/shipments.ts that differed from the file at its recorded Git revision. The active manifest records both values. The audit checks both and reports the discrepancy. The original benchmark inputs are unchanged. The origin of that one historical checksum remains unknown.
- Verified the frozen development and holdout question files and the three adapter datasets, including release IDs, source IDs, duplicates within files and family isolation within each dataset. The 76, 144 and 16 adapter rows are separate experimental collections. They are not 236 independent evaluation cases.

## References and limits

The library links to introductory reading and topic references. The [ASCM dictionary](https://www.ascm.org/learning-development/certifications-credentials/dictionary/) is a general reference. Other entries link to [Oracle on reorder points](https://docs.oracle.com/cd/A60725_05/html/comnls/us/inv/roplan.htm), [Odoo on picking strategies](https://www.odoo.com/documentation/17.0/applications/inventory_and_mrp/inventory/routes/strategies/removal.html), and [UPS on package measurements](https://www.ups.com/us/en/support/shipping-support/shipping-dimensions-weight). Links open only on request. Some ASCM pages were accessible through search excerpts only. The automatic checks validate URL format, not continuous availability, editorial accuracy or vendor policy. Examples illustrate concepts. They are not values from the user's business.

## What the model test measured

In a ten-question probe without the textbook terms, topic titles alone led to six correct selections. Sending short definitions led to ten. The next ten questions produced nine correct selections and one clarification. Revising a definition helped the serial-number case but a later run missed dimensional weight. This sensitivity is why the suite reruns all cases together. Related-topic hints can explain a few common patterns if inference is unavailable or unclear. They have a separate label.

The final run passed 94 typed questions. Of 24 live model requests, four tested existing workspace behavior and 20 tested paraphrased concepts. All 20 returned the expected education IDs without a related-topic fallback. These are development figures from a single Mac and a fixed model tag. They include prompts used to improve the system. They cannot estimate accuracy on unseen language. No model weights changed.

Before spending time on another adapter, collect fresh questions across several users. Keep each scenario family in one split, including its paraphrases. Compare the unchanged selector and a separate adapter with identical guide versions and inputs. Grade topic choice, appropriate clarification, incorrect record claims, action safety and latency. Use an untouched set for the decision. Keep changing business facts out of the training data.

## Reproduction

Run the [project checks](../../../README.md#verify-a-change) with the Git revisions available locally. The data audit rejects changes to a pinned file. Review the changed entries, update the corresponding digest in active-manifest.json and rerun the audit. Preserve the historical manifest and releases for reproducibility.

The signed-in production browser test checks login, first-order guidance, a definition, navigation, limits on private record access and clearing chat on logout. Chat stays in the browser in that mode. Local Vite can use the cached model and a local PostgreSQL verifier. The production build passed locally. Docker, a real hosted rollout, physical phones, other browsers and an independent user study remain unverified.
