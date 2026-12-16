// Run through test-guide-browser.py, which provisions a fresh, private workspace.
import assert from 'node:assert/strict';
import { chromium } from 'playwright';

assert.equal(process.env.LOGISTICS_BUSINESS_KEY, 'guide-test');
const origin = 'http://127.0.0.1:5187';
const browser = await chromium.launch();
const page = await browser.newPage({viewport: {width: 1320, height: 830}});
page.setDefaultTimeout(5000);
const errors = [];
page.on('pageerror', error => errors.push(error.message));
page.on('request', request => {
  if (!request.url().startsWith(origin + '/')) errors.push('Unexpected external request');
});
const button = name => page.getByRole('button', {name, exact: true});
const chat = page.getByRole('dialog');
const messages = chat.locator('.shipping-chat-message.assistant');
const question = page.getByLabel('Your question');
const field = name => page.locator('[name="' + name + '"]');
const status = page.locator('main [role=status]');
const today = new Date().toISOString().slice(0, 10);
const later = new Date(Date.now() + 3 * 86400000).toISOString().slice(0, 10);

const selectorErrors = [];
async function ask(input, expected, needsModel = false) {
  const start = performance.now();
  const response = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/internal/local-guide'), {timeout: 35000});
  await question.fill(input);
  await question.press('Enter');
  const result = await response;
  assert(result.ok());
  const reply = await result.json();
  if (reply.generationMs) console.log('Selector round trip (ms)', Math.round(performance.now() - start));
  await chat.locator('.shipping-chat-wait').waitFor({state:'detached', timeout: 35000});
  const text = await messages.last().innerText();
  console.log(input, '→', text.replaceAll('\n', ' ').slice(0, 115));
  if (!expected.test(text)) console.log(result.request().postDataJSON().forms);
  if (needsModel) {
    if (!reply.generationMs || !expected.test(text)) {
      selectorErrors.push({input, expected:String(expected), actual:text, generationMs:reply.generationMs});
    }
  } else assert.match(text, expected);
  return reply;
}

// Playwright storageState excludes tab sessionStorage. Close each context before
// starting the next one so the conversation cannot be recovered from live JS.
async function checkOrderPersistence() {
  let storageState;
  async function session(check) {
    const context = await browser.newContext({ storageState });
    try {
      const tab = await context.newPage();
      await tab.goto(origin);
      const click = name => tab.getByRole('button', { name, exact: true }).click({ timeout: 5000 });
      await click('Ask LogisticsNerd');
      const input = tab.getByLabel('Your question');
      await input.waitFor({ timeout: 5000 });
      assert.equal(await input.inputValue(), '');
      assert.equal(await tab.locator('.shipping-chat-message').count(), 0);
      const askOrder = async (text, expected) => {
        const wait = tab.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/internal/local-guide'));
        await input.fill(text);
        await input.press('Enter');
        const response = await wait;
        assert.equal(response.status(), 200);
        await tab.locator('.shipping-chat-wait').waitFor({state:'detached'});
        assert.match(await tab.locator('.shipping-chat-message.assistant').last().innerText(), expected);
      };
      await check(tab, askOrder, click);
      storageState = await context.storageState();
    } finally {
      await context.close();
    }
  }
  await session(async (tab, askOrder) => {
    await askOrder('Ana ordered 13 white cups.', /How many have been sent/);
    await askOrder('I sent five to Ana.', /8 remaining/);
    await askOrder('Actually six.', /7 remaining/);
    await askOrder('I ordered 26 red cups from Factory A. Eleven arrived.', /15 remaining/);
    await askOrder('Four more arrived.', /11 remaining/);
    await tab.getByLabel('Your question').fill('unsent private draft');
  });
  assert.match(JSON.stringify(storageState), /logisticsnerd\.orders\.v1/);
  assert.doesNotMatch(JSON.stringify(storageState), /white cups|Factory A|unsent private draft|actionReview/);
  await session(async (_, askOrder) => {
    await askOrder('Sorry, the original delivery was ten.', /12 remaining/);
    await askOrder('How many do I owe Ana?', /7 remaining/);
    await askOrder('What if I send two more?', /would leave 5/);
  });
  await session(async (_, askOrder) => {
    await askOrder('Sum up both.', /7 remaining[\s\S]*12 remaining/);
  });
  await session(async (tab, _, click) => {
    await click('More tools');
    await tab.getByText('Clear conversation', {exact:true}).click();
    await click('Clear chat');
  });
  assert.doesNotMatch(JSON.stringify(storageState), /logisticsnerd\.orders\.v1/);
  console.log('Passed order recall, correction and erasure across fresh browser sessions.');
}

let retainedQuestion = 'How do I enter my first order?';
async function stillOpen() {
  await chat.waitFor();
  await chat.getByRole('log').getByText(retainedQuestion, {exact: true}).waitFor();
}

async function navigate(label) {
  await page.getByRole('navigation', {name:'Workspaces'}).getByText(label, {exact:true}).click();
  await stillOpen();
  await page.locator('main form').first().waitFor();
}

async function save(id, fields, submit) {
  const form = page.locator('#' + id);
  for (const [name, value] of Object.entries(fields)) {
    const control = form.locator('[name="' + name + '"]');
    if (value === true) await control.selectOption({index: 1});
    else await control.fill(value);
  }
  await stillOpen();
  const formHandle = await form.elementHandle();
  const posted = page.waitForResponse(r => r.request().method() === 'POST' && r.url().includes('/api/'));
  await form.getByRole('button', {name:submit, exact:true}).click();
  const response = await posted;
  assert(response.ok(), await response.text());
  await page.waitForFunction(form => !form.isConnected || document.querySelector('main .error'), formHandle);
  assert.equal(await page.locator('main .error').count(), 0, await status.innerText());
  await stillOpen();
}

async function openTools() {
  if (await button('More tools').isVisible()) await button('More tools').click();
}
async function review(action) {
  await openTools();
  const details = chat.locator('.shipping-chat-action');
  if (!await details.locator('select').isVisible()) await details.locator('summary').click();
  await details.locator('select').selectOption({label:action});
  await button('Check selected records and form').click();
  await chat.locator('.shipping-chat-confirm').click();
  await messages.last().getByText('Confirmed action', {exact:true}).waitFor();
  assert(!(await page.evaluate(() => JSON.stringify(sessionStorage))).includes('actionReview'));
  assert.equal(await button('More tools').isVisible(), true);
}

try {
  for (const path of ['/shipping-lab.html', '/supplier-comparison.html', '/api/demo/workflow', '/api/shipping/compare', '/api/procurement/estimates']) {
    assert.equal((await page.request.get(origin + path)).status(), 404, path);
  }
  await page.goto(origin);
  await button('Ask LogisticsNerd').click();
  await page.locator('#setup-form').waitFor();
  await ask('Save is still pending. Should I press it again?', /Don’t submit again/);
  await ask('What next?', /check the exact saved record/);
  const stock = await ask('Received 50, 3 damaged and 8 reserved. How many available?', /39 available/);
  assert.equal(stock.generationMs, null);
  await ask('Split USD 10 freight across 3 shipments', /USD 3.34 to 1 and USD 3.33 to 2/);
  if (process.env.LOGISTICS_GUIDE_OLLAMA_PORT) {
    await ask('Calculate my freight allocation', /relative weights/, true);
  }
  await ask('How do I enter my first order?', /Create my workspace/);
  await ask('I have no idea where to start', /one step at a time/);
  assert.equal(await chat.getByLabel('Guide detail').isVisible(), false);
  await button('Check my work').click();
  await messages.last().getByText(/business called/).waitFor();
  await button('Create my workspace').click();
  await chat.getByRole('status').filter({hasText:/business called/i}).waitFor();
  await ask('which field is missing?', /business called/);
  await save('setup-form', {business_name:'Blue Mug Shop'}, 'Create my workspace');
  await chat.locator('#shipping-chat-status').filter({hasText:/Add your first item/}).waitFor();
  await ask('Someone ordered five mugs from me', /MUG-001/);
  await ask('What next?', /Items/);
  const table = name => page.locator('[data-table="' + name + '"]').first().click();
  await table('items');
  await ask('What is a SKU?', /code for a product/);
  await ask('which fields do I need?', /SKU, Name/);
  await save('record-form', {record_name:'Blue mug', record_sku:'MUG-BLUE'}, 'Add record');
  await ask('done', /Customers/);
  for (const [type, record_name] of [['customers','Sam'], ['suppliers','Kiln'], ['locations','Dock']]) {
    await table(type);
    await save('record-form', {record_name}, 'Add record');
  }
  await ask('next', /Customer orders/);
  await table('customer_orders');
  await save('record-form', {record_order_number:'BL-101', record_customer_id:true, record_order_date:today}, 'Add record');
  await ask('and then?', /Customer order lines/);
  await button('Open order lines').click();
  await ask('the price is $2 each', /200/);
  await save('record-form', {record_order_id:true, record_item_id:true, record_quantity:'5', record_unit_price_minor:'200', record_required_by:later}, 'Add record');
  await table('customer_orders');
  await ask('what now', /Submit to purchasing/);
  page.once('dialog', dialog => dialog.accept());
  await button('Submit to purchasing').click();
  await page.getByText('Submitted · read only').waitFor();
  await ask('what now', /Customer demand/);
  await chat.getByRole('link',{name:'Open Purchasing'}).last().click();
  await stillOpen();
  await page.getByText(/BL-101 · local/).first().waitFor();
  await page.reload();
  await stillOpen();
  await page.locator('#quote').waitFor();
  await ask('now what', /Record a supplier quote/);
  await save('quote', {supplier_id:true, item_id:true, quantity_priced:'8', capacity_quantity:'6', price_minor:'100', expected_date:today, expires_at:later+'T17:00'}, 'Save quote version');
  await ask('done', /Create a purchase draft/);
  await save('draft', {supplier_id:true}, 'Create draft');
  await ask('done', /Add a purchase line/);
  await page.locator('#line [name=purchase_order_id]').selectOption({index:1});
  await page.locator('#line [name=quote_version_id]').selectOption({index:1});
  const purchaseQuantity = page.locator('#line [name=quantity]');
  assert.equal(await purchaseQuantity.inputValue(), '6');
  await purchaseQuantity.fill('7');
  await button('Add line').click();
  await chat.getByRole('status').filter({hasText:/is 6/}).waitFor();
  await save('line', {quantity:'5'}, 'Add line');
  await ask('what next?', /Allocate to a customer/);
  const allocation = page.locator('#allocation');
  await allocation.locator('select').first().selectOption({index:1});
  await allocation.locator('select').last().selectOption({index:1});
  await allocation.locator('input').first().fill('6');
  await chat.locator('.shipping-chat-problem').filter({hasText:/Allocated quantity.*is 5/}).waitFor();
  await allocation.locator('input').first().fill('5');
  assert.equal(await chat.locator('.shipping-chat-problem').isVisible(), false);
  const context = chat.getByLabel('Record context');
  await openTools();
  await context.selectOption('allocation');
  await ask('Save allocation for customer line #99', /doesn’t match/);
  const checked = await ask('check my allocation', /Allocate to a customer/);
  assert.equal(checked.verifiedRecords['Customer order'], 'BL-101');
  assert(!(await page.evaluate(() => JSON.stringify(sessionStorage))).includes('BL-101'));
  await openTools();
  await context.selectOption('');
  await review('Save allocation');
  await allocation.locator('input').first().fill('4');
  assert.equal(await chat.getByText('Confirmed action').count(), 0);
  await save('allocation', {quantity:'5'}, 'Save allocation');
  await ask('done', /partial check/);
  await page.locator('#approve [name=purchase_order_id]').selectOption({index:1});
  await openTools();
  await context.selectOption('approval');
  const approval = await ask('ready for approval?', /partial check/);
  assert.equal(approval.verifiedRecords['Approval permission verified'], 'Yes');
  await openTools();
  await context.selectOption('');
  await button('Hide tools').click();
  await save('approve', {purchase_order_id:true}, 'Approve purchase');
  await ask('Where should I record the goods when they arrive?', /Stock location/);
  const receiptQuestion = 'Which purchase order is this receipt linked to?';
  await ask(receiptQuestion, /Receipt number for chat/);
  await page.locator('#delivery [name=po_line_id]').selectOption({index:1});
  await openTools();
  await context.selectOption('receipt');
  await ask(receiptQuestion, /purchase order #1/i);
  await openTools();
  await context.selectOption('');
  await button('Help with receiving').click();
  await messages.last().getByText(/delivery document/).waitFor();
  await ask('where do I find the allocation ID?', /Customer allocations/);
  await page.locator('#delivery [name=quantity]').fill('5');
  await field('allocations').fill('1, 1, 6');
  await field('allocations').blur();
  await chat.locator('.shipping-chat-problem').filter({hasText:/reserve 6/}).waitFor();
  await ask('Did I mess up?', /at most/);
  await field('allocations').fill('1, 1, 5');
  assert.equal(await chat.locator('.shipping-chat-problem').isVisible(), false);
  await save('delivery', {delivery_ref:'KILN-101', po_line_id:true, location_id:true, quantity:'5', allocations:'1, 1, 5'}, 'Record delivery and reservations');
  await openTools();
  await context.selectOption('saved');
  await ask(receiptQuestion, /Receipt #1 is linked to purchase order #1/);
  await page.locator('#saved-receipt').fill('999');
  await ask(receiptQuestion, /couldn’t find/);
  await openTools();
  await context.selectOption('');
  await button('Help with receiving').click();
  await messages.last().getByText(/confirmed the last receipt/).waitFor();
  await chat.getByRole('link', {name:'Open Shipping'}).last().click();
  await stillOpen();
  await page.locator('#create-shipment-form').waitFor();
  await ask('what next?', /Shipment number/);
  await ask('Can I ship the available units now and keep the rest pending?', /Leave the rest open/);
  await button('Plan a split shipment').click();
  for (const [part, quantity] of [['first','2'], ['second','3']]) {
    await field(part).selectOption({index:1});
    await field(part + 'Quantity').fill(quantity);
  }
  await button('Review split').click();
  await button('Confirm and show steps').click();
  await chat.getByText(/Split guidance/).waitFor();
  await button('Back to chat').click();
  await stillOpen();
  await field('shipment_number').fill('SHIP-101');
  await review('Create shipment draft');
  await save('create-shipment-form', {}, 'Create draft');
  await page.locator('#shipment-line-form').waitFor();
  await ask('next', /Add reserved items/);
  await field('reservation_id').selectOption({index:1});
  await page.locator('#shipment-line-form [name=quantity]').fill('6');
  await chat.getByRole('status').filter({hasText:/is 5/}).waitFor();
  await page.locator('#shipment-line-form [name=quantity]').fill('4');
  assert.equal(await chat.locator('.shipping-chat-problem').isVisible(), false);
  await page.locator('#shipment-line-form [name=quantity]').fill('6');
  await button('Add shipment line').click();
  await chat.getByRole('status').filter({hasText:/is 5/}).waitFor();
  await ask('What went wrong?', /Available to plan/);
  await save('shipment-line-form', {reservation_id:true, quantity:'5'}, 'Add shipment line');
  await button('Dispatch shipment').waitFor();
  await ask('next', /Dispatch this shipment/);
  await field('carrier').fill('Harbor');
  await field('tracking_ref').fill('TRACK-101');
  await review('Dispatch shipment');
  await save('dispatch-form', {}, 'Dispatch shipment');
  await page.locator('#tracking-form').waitFor();
  await field('event').selectOption('delivered');
  await save('tracking-form', {}, 'Save carrier update');
  await ask('next', /shows Delivered/);
  assert.match(await page.locator('main table').first().innerText(), /Blue mug\s+5\s+0\s+5\s+5/);
  await page.goBack();
  await stillOpen();
  await page.goForward();
  await stillOpen();
  await navigate('Business setup & records');
  await button('Business settings').click();
  await ask('next', /Back to records/);
  retainedQuestion = 'What is a SKU?';
  await button('Back to records').click();
  await stillOpen();
  await page.setViewportSize({width:375, height:667});
  assert.equal(await chat.evaluate(panel => panel.scrollWidth <= panel.clientWidth), true);
  await button('What next?').click();
  await messages.last().getByText(/every item as delivered/).first().waitFor();
  await ask('Explain this screen', /customer/);
  // The expanded conversation has passed the 40-turn window.
  retainedQuestion = 'Explain this screen';
  assert.equal(await chat.locator('.shipping-chat-message.user').count() + await chat.locator('.shipping-chat-notice').count(), 40);
  await question.fill('Can I use two suppliers?');
  // A short service interruption during navigation should not lose the panel or draft.
  await page.route('**/internal/local-guide', route => route.fulfill({status:503}), {times:1});
  await navigate('Purchasing');
  await chat.locator('#shipping-chat-status').filter({hasText:/All items delivered/}).waitFor();
  assert.equal(await question.inputValue(), 'Can I use two suppliers?');
  await button('Close chat').click();
  await page.reload();
  await button('Ask LogisticsNerd').click();
  await stillOpen();
  assert.equal(await question.inputValue(), 'Can I use two suppliers?');
  await button('Next in Purchasing').waitFor();
  await openTools();
  for (const width of [320, 375, 430]) {
    await page.setViewportSize({width, height:600});
    assert(await chat.evaluate(panel => {
      const tools = panel.querySelector('#guide-tools');
      const input = panel.querySelector('textarea').getBoundingClientRect();
      return tools.scrollWidth <= tools.clientWidth && input.top >= tools.getBoundingClientRect().bottom
        && input.bottom <= panel.getBoundingClientRect().bottom;
    }), 'The composer should remain visible below the tools at ' + width);
  }
  await page.keyboard.press('Escape');
  await stillOpen();
  await openTools();
  await chat.getByText('Clear conversation', {exact:true}).click();
  await button('Cancel').click();
  await button('Hide tools').click();
  await stillOpen();
  assert.equal(await question.inputValue(), 'Can I use two suppliers?');
  await openTools();
  await chat.getByText('Clear conversation', {exact:true}).click();
  await button('Clear chat').click();
  await page.reload();
  await chat.waitFor();
  assert.equal(await messages.count(), 0);
  assert.equal(await question.inputValue(), '');
  await page.setViewportSize({width:1320, height:830});
  await ask('Ana ordered 13 white cups.', /How many have been sent/);
  await ask('I sent five to Ana.', /8 remaining/);
  await ask('Actually six.', /7 remaining/);
  await ask('What is a backorder?', /still owe/);
  await page.reload();
  await chat.waitFor();
  await ask('How many do I still owe her?', /Ana.*7 remaining/);
  await openTools();
  await chat.getByText('Clear conversation', {exact:true}).click();
  await button('Clear chat').click();
  await page.reload();
  await chat.waitFor();
  assert.equal(await messages.count(), 0);
  const interrupted = 'Did I already submit the order?';
  let release;
  const held = new Promise(resolve => { release = resolve; });
  await page.route('**/internal/local-guide', async route => {
    if (route.request().method() !== 'POST') return route.continue();
    await held;
    await route.abort().catch(() => {});
  });
  await question.fill(interrupted);
  await question.press('Enter');
  await chat.locator('.shipping-chat-wait').waitFor();
  await page.getByRole('navigation', {name:'Workspaces'}).getByText('Shipping', {exact:true}).click();
  release();
  await page.unroute('**/internal/local-guide');
  await chat.waitFor();
  assert.equal(await question.inputValue(), interrupted);
  await question.fill('');
  {
    let selections = 0;
    for (const [screen, prompts] of Object.entries({
      'Business setup & records': [
        ['How do I set up a place to keep my stuff?', /Locations/],
        ['What about when I have 2 warehouses?', /different name/],
        ['Can I give an employee a login here?', /doesn’t give them a login/],
        ['I have a spreadsheet, can i just import it?', /no spreadsheet import/],
        ['How do I charge sales tax?', /billing system/],
        ['Do you have a barcode scanner?', /no barcode scanner/],
        ['can i add my own columns?', /Add a field/i],
        ['I accidentally archived a customer, where did they go?', /Restore/i],
        ['can I change the quantity after I submit?', /locks the order/i],
        ['how do I make another order?', /Order number/i],
        ['how do I put my new product in here?', /SKU and Name/i],
        ['can you tell me the weather?', /enter an order/i, true],
      ],
      Purchasing: [
        ['The total price is 12.50 for all five. What number do I type?', /one item/],
        ['How do I match an order to the right buyer?', /order number/i, true],
        ['Does approving it mean I have the goods?', /adds no stock/],
        ['I ordered 10 but they only sent 6. what now?', /only the units/],
        ['Can I use two vendors on one order?', /one supplier/],
        ['How can I tell if my stock is already spoken for?', /Reserved/i],
        ['How do i know what I still need to buy?', /Remaining to buy/i],
        ['What if my supplier changes the price?', /new quote version/i],
        ['why is approve failing?', /free stock/i],
        ['the package came in, where do i put it?', /delivery document/i],
        ['did it go through? should i try again?', /refresh/i],
        ['how much did we get so far?', /Read progress/i],
        ['whats the difference between reserved and inbound?', /Inbound units/i],
      ],
      Shipping: [
        ['My internet went out when I was shipping. Should I click again?', /Don’t submit again/],
        ['Where can I see where my package is right now?', /with the carrier/],
        ['Two couriers are bringing this to the customer. How do i record that?', /separate drafts|split shipment/i, true],
        ['Can I get a refund?', /billing system/],
        ['does a draft take stuff out of inventory?', /leaves goods in stock/i],
        ['how do i mail part now and part next week?', /Plan a split shipment/i, true],
        ['where do i buy the postage?', /with the carrier/i],
        ['can i fix a mistake in a saved shipment line?', /can’t edit/i],
        ['my customer says it never arrived, can i undo delivered?', /Delivered is final/i],
        ['what is this page for?', /Dispatch takes/i],
        ['Can you send a text to my customer?', /can’t contact/i],
      ],
    })) {
      await page.getByRole('navigation', {name:'Workspaces'}).getByText(screen, {exact:true}).click();
      await chat.waitFor();
      await page.locator('main form').first().waitFor();
      for (const [prompt, expected, needsModel] of prompts) {
        if (needsModel && !process.env.LOGISTICS_GUIDE_OLLAMA_PORT) continue;
        const result = await ask(prompt, expected, needsModel);
        if (result.generationMs > 0) selections++;
      }
    }
    console.log(selections, 'questions routed through local Ministral');
  }
  await openTools();
  await chat.getByLabel('Browse logistics topics').selectOption('Lead time');
  await messages.last().getByText(/Lead time is the time/).waitFor();
  await ask('What is a backorder?', /still owe/);
  await ask('Give me an example', /six now/);
  await ask('What is the difference between FIFO and FEFO?', /earliest expiry/);
  await ask('What is a reorder point?', /35 units/);
  await ask('Explain cycle counting', /small group/);
  if (process.env.LOGISTICS_GUIDE_OLLAMA_PORT) {
    for (const [q, expected] of [
      ['What do you call the gap between ordering supplies and being able to use them?', 'learn.lead-time'],
      ['Which method uses the batch that will go bad soonest?', 'learn.fefo'],
      ['Why would I keep a cushion of extra units for late trucks?', 'learn.safety-stock'],
      ['How do I measure how often I sell through the goods I hold?', 'learn.inventory-turnover'],
      ['What do you call the final leg from the depot to a home?', 'learn.last-mile'],
      ['What is it called when goods go from the arriving truck straight to a departing truck?', 'learn.cross-docking'],
      ['How can I count one shelf each day instead of shutting the entire warehouse?', 'learn.cycle-count'],
      ['What is the document that lists everything inside a box?', 'learn.packing-list'],
      ['What if the courier prices my parcel by size instead of kilos?', 'learn.dimensional-weight'],
      ['What can show that the driver actually handed over the parcel?', 'learn.proof-of-delivery'],
      ['Which document asks the buyer to pay for the order?', 'learn.invoice'],
      ['What do we call the smallest batch that a vendor will sell?', 'learn.moq'],
      ['What is the name for products coming back from a buyer to a store?', 'learn.reverse-logistics'],
      ['Which metric tells me the share of orders that arrive complete and on schedule?', 'learn.otif'],
      ['What is the code that identifies a single device and no other device?', 'learn.serial-number'],
      ['Which method sends out the goods we received earliest?', 'learn.fifo'],
      ['What do you call collecting the right products from bins before boxing them?', 'learn.order-picking'],
      ['What do you call an order we still owe someone because the shelves were empty?', 'learn.backorder'],
      ['What is the term for moving newly arrived goods onto their assigned shelf?', 'learn.putaway'],
      ['What do we call the forecast of when a truck will reach us?', 'learn.eta'],
    ]) {
      const result = await ask(q, /Logistics basics|Related logistics topic|LogisticsNerd|App guide/);
      if (!result.generationMs || result.sources[0]?.id !== expected) {
        selectorErrors.push({q,expected,actual:result.sources[0]?.id});
      }
    }
  }
  await checkOrderPersistence();
  assert.deepEqual(selectorErrors, []);
  assert.deepEqual(errors, []);
  console.log('Passed full browser walkthrough.');
} catch (error) {
  console.error(await status.textContent({timeout:500}).catch(() => ''), await messages.last().innerText({timeout:500}).catch(() => ''));
  throw error;
} finally {
  await browser.close();
}
