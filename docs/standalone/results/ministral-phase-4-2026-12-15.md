# Phase 4 · Checked calculations in chat

## What the guide checks

Local and hosted chat share the same calculator. Pending operations take priority. Complete calculations bypass generation and use integer quantities and minor currency units. For incomplete calculation requests the local selector can choose a reviewed question about missing inputs. Its response schema has no field for a numeric answer.

| Question | Expected check |
| --- | --- |
| Ordered 61, received 24 and received 9 more. How many still due? | 28 outstanding |
| Lee ordered 24. We delivered 17 and still owe 9. Looks fine, right? | 7 outstanding, claim 2 too high |
| 70 ordered, 50 received, 8 damaged, 4 returned to supplier, 7 reserved | 20 outstanding, 38 usable and 31 available |
| 6 books cost USD 14.75 including USD 4.25 postage. Excluding postage, how many cents per book? | 175 cents per book |
| Convert 225 EUR minor units to EUR | EUR 2.25 |
| Allocate USD 0.05 freight by weight 1:1:1 | USD 0.02, USD 0.02 and USD 0.01 |
| 50% off USD 0.01 | USD 0.01 payable |

An order balance counts physical receipts. Damage and supplier returns reduce usable stock separately. The calculation assumes disjoint counts from one item or lot. Confirm replacement obligations separately. Customer returns require inspection before counting them as available. Verified record checks and split-shipment reviews retain their own validation.

For equal shares, divide in minor units and distribute the remainder one unit at a time. For up to 20 positive whole weights, allocate the largest fractional shares first, breaking ties in input order. Discounts accept up to two percentage decimal places. Round the final payable amount half up once. Check the applicable company policy before using these conventions.

## Verification and limits

The calculator passed all 24 original arithmetic questions with the expected quantity and unit. The test uses the existing question generator and supplies only the questions to the app. Separate checks cover conflicting balances, zero and excessive quantities, mixed currencies, rounding, and conservation of 303 freight totals across three weight sets.

Run the following from the repository root with the local models provisioned.

```sh
npm test
.venv/bin/python -m unittest discover -s scripts -p 'test_ministral*.py'
LOGISTICS_GUIDE_BACKEND=mlx npm run test:guide -- --with-model
LOGISTICS_GUIDE_BACKEND=ollama npm run test:guide -- --with-model
npm run test:guide:hosted
```

The browser checks exercise local inference for missing freight inputs, direct arithmetic, order recall and hosted isolation. These are development checks. Independent evaluation is still pending. The parser recognizes a limited range of English phrasing. Use digits without thousands separators, one item and one currency per calculation. Unsupported wording can still reach general help. No exchange rates, tax policies, inferred replacement obligations or weight updates are included.
