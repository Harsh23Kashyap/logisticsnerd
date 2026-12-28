import {expect, it} from 'vitest';
import {topics, lookup} from '../server/logistics-library.mjs';
import {browserAnswer} from '../src/browser-guide.mjs';

it('offers distinct, offline topics with reference links', () => {
  expect(topics.length).toBeGreaterThanOrEqual(64);
  expect(new Set(topics.map(topic => topic.id)).size).toBe(topics.length);
  expect(new Set(topics.map(topic => topic.title)).size).toBe(topics.length);
});
it.each(topics)('teaches $title by name with a short example', topic => {
  expect(new URL(topic.url).protocol).toBe('https:');
  expect(topic.summary.trim()).toBeTruthy();
  expect(topic.example.trim()).toBeTruthy();
  expect(topic.id).toMatch(/^learn\.[a-z0-9-]+$/);
  expect(topic.aliases).toHaveLength(new Set(topic.aliases).size);
  for (const name of [topic.title, ...topic.aliases]) {
    expect(lookup('What is ' + name + '?')?.sources[0]?.id, name).toBe(topic.id);
    const reply = lookup(name);
    expect(reply?.sources[0].id).toBe(topic.id);
    expect(reply.steps).toEqual([topic.example]);
    expect(lookup('Give me an example',reply.answer).answer).toBe(topic.example);
    expect(lookup(name,undefined,true).steps).toEqual([]);
  }
});

it.each([
  ['Which purchase order is this receipt linked to?', /can’t verify a saved receipt/],
  ['Where should I record the goods when they arrive?', /Stock location/],
  ['Can I ship the available units now and keep the rest pending?', /Leave the rest open/],
  ['What is the difference between a receipt and an invoice?', /asks for payment/],
  ['What is FIFO vs FEFO?', /earliest expiry/],
  ['Why is my approval failing?', /authorized/],
])('keeps browser-only help grounded for %s', (content,expected) => {
  const reply = browserAnswer('/purchasing.html',[{role:'user',content}],{},[]);
  expect(reply.answer).toMatch(expected);
  expect(reply.verifiedRecords).toBeUndefined();
  expect(reply.actionReview).toBeUndefined();
});

it.each(['Which purchase order is this receipt linked to?', 'What is my PO balance?',
  'How do I save my receipt?', 'What is the temperature of a warehouse location?',
  'What is the ETA of my shipment?', 'What should I do next?', 'Can I undo dispatch?'
])('does not mistake a task or a live record for a definition: %s', question => {
  expect(lookup(question)).toBeNull();
});

it('keeps purchasing quantities distinct from inbound logistics', () => {
  const answer = browserAnswer('/purchasing.html', [{role:'user',content:'what is the difference between reserved and inbound?'}], {}, []);
  expect(answer.answer).toContain('Remaining to buy');
});

it('distinguishes orders, receipts and the number identifying a receipt', () => {
  expect(lookup('compare a purchase order and an order').sources.map(s => s.id))
    .toEqual(['learn.purchase-order', 'learn.order']);
  expect(lookup('receipt number vs receipt').sources.map(s => s.id))
    .toEqual(['learn.receipt-number', 'learn.goods-receipt']);
});
