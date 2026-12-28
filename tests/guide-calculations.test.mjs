import { describe, expect, it } from 'vitest';
import { allocateFreight, calculationReply } from '../server/guide-calculations.mjs';
import { browserAnswer } from '../src/browser-guide.mjs';

describe('checked arithmetic', () => {
  it.each([
    ['I ordered 90 units and received 38. How many still due?', '52 outstanding'],
    ['Ordered 55, shipped 12 and shipped 9 more. How many left?', '34 outstanding'],
    ['Ordered 40 and received 12 how many remain?', '28 outstanding'],
    ['45 ordered, 45 shipped. What remains?', '0 outstanding'],
    ['Lee ordered 24. We delivered 17 and still owe 9. Looks fine, right?', '7 outstanding. The claimed balance is 2 too high'],
    ['85 ordered, 32 sent, 48 still due', '5 too low'],
    ['20 ordered, 18 sent, 2 still due', 'claimed balance matches'],
    ['70 ordered, 50 received, 8 damaged, 4 returned to supplier, 7 reserved', '20 outstanding. 50 received − 8 damaged − 4 sent back = 38 usable. 38 usable − 7 reserved = 31 available'],
    ['I have 88 on hand and 33 reserved. How many are available?', '55 available'],
    ['10 on hand, 10 reserved', '0 available'],
    ['USD 10.29 to cents', '1029 cents'],
    ['Convert 7 cents to dollars', 'USD 0.07'],
    ['Convert 225 EUR minor units to EUR', 'EUR 2.25'],
    ['GBP 5.07 in minor units', '507 minor units'],
    ['field says unit price in minor units. 5 mugs cost $12.50 altogether. usd. what do i type?', '250 cents each'],
    ['Split $10 freight across 3 shipments', 'USD 3.34 to 1 and USD 3.33 to 2'],
    ['Allocate USD 0.05 freight by weight 1:1:1', 'USD 0.02, USD 0.02, USD 0.01'],
    ['Split $10.01 freight between 3 and 1', 'USD 7.51, USD 2.50'],
    ['Apply 35 percent off 8600 cents. Payable cents?', '5590 cents'],
    ['12.5% off $19.99', 'USD 17.49 payable'],
    ['50% off $0.01', 'USD 0.01 payable (1 cent). The payable total is rounded half up'],
    ['100% off USD 15', 'USD 0.00 payable'],
    ['0% off $9007199254740993.01', 'USD 9007199254740993.01 payable'],
  ])('uses exact numbers for %s', (question, expected) => {
    const actual = calculationReply(question);
    expect(actual).toMatchObject({checked:true, calculation:true, steps:[], answer:expect.stringContaining(expected)});
    expect(browserAnswer('/business.html', [{role:'user',content:question}], {}, [])).toEqual(actual);
  });

  it.each([
    'Ordered 9, received 10', '3 received, 4 damaged', 'Received 8, 2 returned',
    '9 received, 7 damaged, 3 reserved', '10 on hand, 7 reserved, 8 reserved',
    '10 on hand, 3.5 reserved', '10 on hand, -3 reserved', '20 ordered, 5 received, 4 sent',
    'Split freight $4 across 0 units', 'Split $12 freight by weight 0:8',
    '5 boxes cost USD 10 including USD 12 postage. Excluding postage, how many cents per box?',
    '5 boxes cost USD 10 including USD 2 freight', '5 boxes cost USD 10 including EUR 2 freight',
    '20 ordered, 5 shipped, 5 sent', 'GBP 4 in cents', 'Split $10 across 1,000 units',
    '125% off $10', '-10% off $10', 'EUR 1.234 in minor units', '100 minor units to dollars',
    'Convert EUR 12.34 to USD', '10% off $20 plus tax', 'Split $10 freight by weight 1:-2',
  ])('does not certify ambiguous or invalid inputs for %s', question => {
    expect(calculationReply(question)).toMatchObject({checked:false, steps:[]});
  });

  it('conserves every minor unit and stays within one of each exact share', () => {
    for (const weights of [[1n,1n,1n], [5n,11n,23n], [1n,9007199254740993n]]) {
      const denominator = weights.reduce((a,b) => a+b);
      for (let total = 0n; total <= 100n; total++) {
        const shares = allocateFreight(total, weights);
        expect(shares.reduce((a,b) => a+b)).toBe(total);
        shares.forEach((share,i) => {
          const delta = share * denominator - total * weights[i];
          expect(delta > -denominator && delta < denominator).toBe(true);
        });
      }
    }
  });
});
