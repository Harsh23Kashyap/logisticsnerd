import { describe, expect, it } from 'vitest';
import { browserAnswer } from '../src/browser-guide.mjs';
import { workspaceStages } from '../src/domain/workspace-guide.ts';
import { receiptStages } from '../src/domain/receiving-guide.ts';

const pages = { business:'/business.html', purchasing:'/purchasing.html', shipping:'/shipments.html', receiving:'/purchasing.html' };
function ask(workflow, stage, content = 'What next?') {
  return browserAnswer(pages[workflow], [{role:'user', content}],
    {active:workflow, depth:'guided', forms:[{workflow,stage}]}, []);
}

describe('Beginner instructions', () => {
  for (const [workflow, stages] of Object.entries({...workspaceStages, receiving:receiptStages})) {
    it.each(stages)(workflow + ' gives short instructions at %s', stage => {
      const result = ask(workflow, stage);
      expect(result.checked).toBe(true);
      const copy = [result.answer, ...result.steps].join(' ');
      expect(copy).not.toMatch(/\b(?:utilize|aforementioned|prerequisite|reconcile|idempotency|subsequently)\b|;/i);
      for (const sentence of copy.split(/[.!?]\s+/)) {
        expect(sentence.trim().split(/\s+/).length, sentence).toBeLessThanOrEqual(20);
      }
    });
  }

  it.each([
    ['business','item','My client just asked for six mugs', /Items/],
    ['business','customer','OK I finished that, where do we go from here?', /Customers/],
    ['business','submit','Oops, I left out an item', /locked/],
    ['purchasing','quote','Can I approve this purchase?', /Record a supplier quote/],
    ['purchasing','supplier','Create a purchase draft', /Suppliers/],
    ['receiving','reference','The driver just dropped off ten boxes', /delivery document/],
    ['shipping','draft','How can I send the box to my client?', /Shipment number/],
    ['shipping','items','Dispatch this shipment', /Add reserved items/],
    ['shipping','dispatch','Record delivered', /Dispatch/],
    ['shipping','delivered','Where am I?', /every item/],
    ['business','delivered','Someone ordered five mugs', /Customer orders/],
  ])('%s resolves "%s" with the current step for "%s"', (workflow, stage, question, expected) => {
    expect(ask(workflow, stage, question).answer).toMatch(expected);
  });
});
