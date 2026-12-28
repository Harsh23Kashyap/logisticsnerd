import { calculationReply } from '../server/guide-calculations.mjs';
import { safeReply } from '../server/guide-safety.mjs';
import { suggestedLesson } from '../server/logistics-library.mjs';
import knowledge from '../docs/standalone/local-ai/knowledge.3.json' with {type:'json'};
import { builtInAnswer } from '../server/guide-answers.mjs';
import { clarification, formSnapshot } from '../server/guide-common.mjs';

// Hosted sessions keep questions in the tab. No model server or private record API.
const instructions = {
  'purchasing.allocate': 'In **Allocate to a customer**, match the purchase line to the customer line. Check the order number and quantity before you save.',
  'shipping.create-draft': 'Check the customer order. In **Prepare a shipment**, enter a unique **Shipment number**. Select **Create draft**. A draft keeps the goods in stock.',
  'shipping.dispatch': 'Check the items on the draft. Enter **Carrier**, **Dispatch date** and a tracking or label reference. Select **Dispatch shipment** only when the goods leave.',
  'shipping.split-and-carriers': 'Check that the customer accepts separate deliveries. For each shipment, use a separate draft. Stay within **Available to plan**. Leave the rest open until you have stock.',
};
export function browserAnswer(page, messages, help, forms) {
  const direct = safeReply(page, messages, help, knowledge.articles) ?? calculationReply(messages.at(-1).content);
  if (direct) return direct;
  const reply = builtInAnswer(page, messages, help, knowledge.articles, formSnapshot(forms));
  if (!reply) return suggestedLesson(messages.at(-1).content, help?.depth === 'concise') ?? {...clarification, generationMs:null};
  if (reply.traceReceipt) return {...reply, answer:'For a new receipt, check the PO number beside **Approved PO line** in Purchasing. I can’t verify a saved receipt in this browser. Check the original delivery document before continuing.'};
  const id = reply.sources[0]?.id;
  if (id === 'purchasing.approve' && reply.answer.includes('Selected purchase for approval')) {
    return {...reply, answer:'Check the quote, expiry, available stock, customer demand and allocations. Ask an authorized person to review the draft before approval.'};
  }
  if (id === 'shipping.split-and-carriers' && reply.answer.includes('already delivered')) {
    return {...reply, answer:'This order is already delivered. For a future split shipment, use separate drafts. ' + instructions[id]};
  }
  return instructions[id] && /Review a form action|Plan a split shipment/.test(reply.answer)
    ? {...reply, answer:instructions[id]} : reply;
}
