import { describe, expect, it } from 'vitest';
import { memoryStore } from '../server/guide-memory.mjs';
import { orderContext, orderMemory, receiptConflict } from '../server/order-memory.mjs';
import benchmark from '../docs/standalone/local-ai/conversations/memory-received.json';

const customer = 'Ana ordered 13 white cups.';
const vendor = 'I ordered 26 red cups from Factory A. Eleven arrived.';
const ana = [customer, 'I sent five to Ana.', 'Actually six.'];

describe('user-reported orders', () => {
  it('preserves corrections across unrelated questions without contaminating them', () => {
    const turns = [...ana, "Anyway, what's a backorder?"];
    expect(orderMemory(turns)).toBeNull();
    expect(orderMemory([...turns, 'How many do I still owe her?']).tasks).toEqual([{
      customer:'Ana', item:'white cups', direction:'outgoing', ordered:13, previous:5, corrected:true,
      sent:6, outstanding:7, evidence:'user', pending:'send', status:'partial',
    }]);
  });

  it('replays every audited balance, retaining later receipts after an earlier correction', () => {
    const questions = benchmark.mixed.map(([q]) => q);
    expect(questions.map((_, i) => orderMemory(questions.slice(0, i+1))?.tasks.map(t => t.outstanding)))
      .toEqual([[15], [8], [7], undefined, undefined, [11], [7], [12], [12, 7]]);
  });

  it('separates similar names, roles and items and asks for ambiguous references', () => {
    const turns = [...ana, 'Anna ordered 20 cups. I sent 8.', 'I ordered 8 jars from Ana. 2 arrived.'];
    expect(orderMemory([...turns, 'How many do I owe Anna?']).tasks[0].outstanding).toBe(12);
    expect(orderMemory([...turns, 'How many do I owe Ana?']).tasks[0].outstanding).toBe(7);
    expect(orderMemory([...turns, 'What is outstanding from supplier Ana?']).tasks[0].outstanding).toBe(6);
    expect(orderMemory([...turns, 'How many do I owe her?'])).toEqual({clarify:true});
    expect(orderMemory([...turns, 'How many do I owe Anita?'])).toEqual({clarify:true});
    const two = [...ana, 'Ana ordered 9 red bowls.'];
    expect(orderMemory([...two, 'What do I owe Ana?'])).toEqual({clarify:true});
    expect(orderMemory([...two, 'How many white cups do I owe Ana?']).tasks[0].outstanding).toBe(7);
  });

  it('does not promote questions, speculation or plans into events', () => {
    for (const proposed of ['What if I sent 2 more?', 'I will ship 3 tomorrow.', 'Did I ship 4?',
      'I might have sent 5.', 'I never sent 6.', 'Should I send 7?', 'Have I sent 2?']) {
      expect(orderMemory([...ana, proposed, 'How many do I owe Ana?']).tasks[0].outstanding).toBe(7);
    }
  });

  it('tracks separate receipts, completion, overages and corrections', () => {
    const turns = [vendor, 'Four more arrived.', 'Sorry, the original delivery was ten.'];
    expect(orderMemory(turns)?.tasks[0]).toMatchObject({received:14, previous:11, outstanding:12});
    expect(orderMemory([...ana, 'I sent 7 more.']).tasks[0]).toMatchObject({status:'complete', pending:null});
    expect(orderMemory([...ana, 'I sent 8 more.']).tasks[0]).toMatchObject({status:'conflict'});
  });

  it('distinguishes unknown movement, zero movement and a corrected order total', () => {
    const start = orderMemory([customer]).tasks[0];
    expect(start.status).toBe('unknown');
    expect(start.sent).toBeUndefined();
    expect(orderMemory([customer, 'I sent zero to Ana.']).tasks[0]).toMatchObject({sent:0, outstanding:13});
    expect(orderMemory([...ana, 'Actually ordered 15.']).tasks[0])
      .toMatchObject({ordered:15, previousOrdered:13, sent:6, outstanding:9});
  });

  it('asks before counting a possible repeat or attaching another recipient', () => {
    expect(orderMemory([...ana, 'I sent six to Ana.'])).toEqual({clarify:true});
    expect(orderMemory(['Ana ordered 13 cups. I sent 2 to Anna.'])).toEqual({clarify:true});
    expect(orderMemory([...ana, vendor, 'The factory sent 3 more.'])).toEqual({clarify:true});
    expect(orderMemory([...ana, vendor, 'The factory sent 3 more.', 'How many do I owe Ana?'])
      .tasks[0].outstanding).toBe(7);
  });

  it('exposes direction and current balances without superseded numbers', () => {
    const memory = orderMemory([...ana, vendor, 'Sum up both']);
    expect(orderContext(memory.tasks)).toEqual([
      {sender:'you', recipient:'Ana', item:'white cups', outstanding:7, status:'partial', evidence:'user'},
      {sender:'Factory A', recipient:'you', item:'red cups', outstanding:15, status:'partial', evidence:'user'},
    ]);
  });

  it('only compares an explicitly linked purchase line to its live record', () => {
    const memory = orderMemory(['PO 19 line 4: ordered 26 red cups. Received 11.']);
    const saved = {kind:'receipt', facts:{'Purchase order':19,'Purchase line':4,'Ordered quantity':26,'Received quantity':12}};
    expect(receiptConflict(memory, saved)).toBe(true);
    expect(receiptConflict(orderMemory([vendor]), saved)).toBe(false);
    saved.facts['Purchase line'] = 5;
    expect(receiptConflict(memory, saved)).toBe(false);
    saved.facts['Purchase line'] = 4;
    saved.facts['Received quantity'] = 11;
    expect(receiptConflict(memory, saved)).toBe(false);
  });
});

describe('encrypted order snapshots', () => {
  const store = memoryStore({LOGISTICS_API_TOKEN:'test-only'}, 'shop', '/business.html');

  it('keeps correction history and active order across unrelated turns', () => {
    let token = null;
    for (const question of [...ana, vendor, 'Four more arrived.', ...Array(45).fill('What is lead time?')]) {
      const state = store.read(token);
      orderMemory([question], state);
      token = store.write(state);
    }
    const restored = store.read(token);
    expect(orderMemory(['Actually three.'], restored).tasks[0].outstanding).toBe(12);
    expect(orderMemory(['Sum up both.'], restored).tasks.map(t => t.outstanding)).toEqual([7, 12]);
    expect(JSON.stringify(restored)).not.toContain('lead time');
    expect(() => memoryStore({LOGISTICS_API_TOKEN:'changed'}, 'shop', '/business.html').read(token)).toThrow();
  });

  it('expires whole orders and preserves the active index', () => {
    const ledger = store.read(null);
    orderMemory(Array(41).fill('Ana ordered 13 cups. I sent 5.'), ledger);
    const restored = store.read(store.write(ledger));
    expect(restored.orders).toHaveLength(40);
    expect(restored.active).toBe(39);
    expect(orderMemory(['Actually six.'], restored).tasks[0].outstanding).toBe(7);
  });
});
