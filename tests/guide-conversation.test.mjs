import { expect, it } from 'vitest';
import { browserAnswer } from '../src/browser-guide.mjs';
import { conversationReply } from '../server/guide-conversation.mjs';
import { orderMemory } from '../server/order-memory.mjs';

const user = content => ({role:'user', content});
const ask = (...questions) => browserAnswer('shipping', questions.map(user), undefined, []);

it('distinguishes billing and contents and explains expiry order', () => {
  expect(ask('Is a packing slip an invoice?').sources.map(s => s.id)).toEqual(['learn.packing-list', 'learn.invoice']);
  expect(ask('Should we rotate stock with earlier expiration first?').answer).toMatch(/earliest expiry.*waste/);
});

it('keeps user notes separate from assistant claims and replaces a corrected instruction', () => {
  const turns = [user('The mirror travels flat.'), {role:'assistant', content:'The vase travels tilted.'},
    user('Correction, the mirror travels vertically.'), user('Recap?')];
  const reply = conversationReply(turns);
  expect(reply.answer).toMatch(/vertically/);
  expect(reply.answer).not.toMatch(/flat|tilted/);
  expect(reply.checked).toBe(false);
  expect(conversationReply([...turns, user('What is an invoice?')])).toBeNull();
  expect(conversationReply([...turns, user('How should the vase stand?')])).toBeNull();
});

it('does not carry instructions into unrelated workflows or repeat a disputed fact', () => {
  const note = user('The frame needs padding.');
  expect(conversationReply([note, user('What do I need to ship an order?')])).toBeNull();
  expect(conversationReply([note, user('The frame needs padding or foam. Recap?')])).toBeNull();
});

it('keeps the transport when the destination changes', () => {
  const answer = ask('The pallets go back to warehouse York by road. Recap?',
    'Actually, Leeds is the warehouse. Where and how?').answer;
  expect(answer).toMatch(/leeds by road/i);
  expect(answer).not.toMatch(/york/i);
});

it('does not infer ownership of an unspecified second item', () => {
  expect(conversationReply([user('Only the trunk is borrowed. Which of the two do we own?')])).toBeNull();
});

it('replaces a reported shipment in a restored order', () => {
  const ledger = {orders:[]};
  orderMemory(['Ana ordered 24 cups.'], ledger);
  orderMemory(['I shipped 12 to Ana.'], ledger);
  const restored = structuredClone(ledger);
  orderMemory(['Correction, we shipped 9.'], restored);
  expect(orderMemory(['How many cups do I owe Ana?'], restored).tasks[0]).toMatchObject({sent:9, outstanding:15});
});

it('preserves uncertainty and refuses unsupported changes', () => {
  const pending = ask('The connection dropped while saving.');
  const messages = [{role:'assistant', content:pending.answer}, user('Should I press it once more?')];
  expect(browserAnswer('shipping', messages, undefined, []).answer).toMatch(/Don’t submit again/);
  expect(ask('Settle the invoice.').answer).toMatch(/can’t issue or settle/);
  expect(ask('Please revoke access.').answer).toMatch(/administrator/);
  expect(ask('Can I approve a superseded quote?').answer).toMatch(/linked version/);
  expect(ask('We mixed several lots.').answer).toMatch(/isolate.*document.*quality/i);
});

it('checks each source balance and conserves stock across transfers', () => {
  const opening = 'North has 3 crates and South holds 8 crates. ';
  expect(ask(opening + 'Move 3 north to south, then ship 10 from south. Total?').answer).toContain('= 1 total');
  for (const step of ['Move 4 north to south', 'Move 2 north to east', 'Transfer 1 south to south', 'Use 9 from south']) {
    expect(ask(opening + step).checked).toBe(false);
  }
});

it('adds handling after a percentage reduction and checks currency and rate', () => {
  expect(ask('Discount of 10% on USD 1.05 plus USD 1.00 freight.').answer).toContain('USD 1.95 payable');
  expect(ask('Rebate 100% on 500 cents plus 16 cents handling. Total cents as one integer?').answer).toBe('16');
  expect(ask('Rebate 101% on 500 cents plus 16 cents handling.').checked).toBe(false);
  expect(ask('Discount 5% on GBP 10 plus USD 2 shipping.').checked).toBe(false);
});

it('conserves units and rounds half up across varied quantities and prices', () => {
  for (let n = 1; n <= 100; n++) {
    const opening = 'Dock holds ' + (3 * n) + ' cartons and Store ' + n + '. ';
    const steps = 'Move ' + n + ' dock to store, then consume ' + (n + 1) + ' from store. Total? Integer only.';
    expect(ask(opening + steps).answer).toBe(String(3 * n - 1));

    const price = 201 * n + 3;
    const fee = n + 5;
    const charge = 'Rebate of 12.5% on ' + price + ' cents plus ' + fee + ' cents handling. Total cents as one integer?';
    expect(ask(charge).answer).toBe(String(Math.round(price * 7 / 8) + fee));
  }
});
