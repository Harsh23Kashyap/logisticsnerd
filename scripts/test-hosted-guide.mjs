// Run only via the disposable database harness after build:production.
import assert from 'node:assert/strict';
import { randomBytes } from 'node:crypto';
import { once } from 'node:events';
import { chromium } from 'playwright';
import { createProductionServer } from '../server/production-gateway.mjs';

assert.equal(process.env.LOGISTICS_BUSINESS_KEY, 'guide-test');
const origin = 'http://127.0.0.1:5188';
const password = randomBytes(32).toString('hex');
const {server} = createProductionServer({env:{
  PORT:'5188', APP_ORIGIN:origin, HOST_OWNER_PASSWORD: password,
  HOST_SESSION_SECRET:randomBytes(32).toString('hex'), LOGISTICS_API_TOKEN:process.env.LOGISTICS_API_TOKEN,
}});
server.listen(5188,'127.0.0.1');
await once(server,'listening');
let browser;
try {
  browser = await chromium.launch();
  const page = await browser.newPage();
  const failures = [];
  page.on('pageerror', err => failures.push(err.message));
  page.on('request', req => {
    if (!req.url().startsWith(origin + '/') || req.url().includes('/internal/') ||
        req.postData()?.includes('backorder')) failures.push('Unexpected chat request');
  });
  await page.goto(origin);
  await page.getByLabel('Owner password').fill(password);
  await page.getByRole('button',{name:'Sign in'}).click();
  await page.locator('#setup-form').waitFor();
  await page.getByRole('button',{name:'Ask LogisticsNerd'}).click();
  const chat = page.getByRole('dialog');
  const ask = async (question, expected) => {
    const composer = chat.getByLabel('Your question');
    const next = await chat.locator('.assistant').count();
    await composer.fill(question);
    await composer.press('Enter');
    await chat.locator('.assistant').nth(next).getByText(expected).first().waitFor({timeout:5000});
  };
  await ask('The save button is spinning. Should I click again?', /Don’t submit again/);
  await ask('What now?', /check the exact saved record/);
  await ask('Received 50, 3 damaged and 8 reserved. How many available?', /39 available/);
  await ask('12.5% off $19.99', /USD 17.49 payable/);
  await ask('I have never used anything like this before', /Create my workspace/);
  await ask('Did I make a mistake?', /business called/);
  await page.getByRole('button',{name:'More tools'}).click();
  await chat.getByLabel('Guide detail').selectOption('concise');
  await page.getByRole('button',{name:'Hide tools'}).click();
  await page.locator('#setup-form [name=business_name]').fill('Test shop');
  await ask('What next?', /Create my workspace/);
  assert(!/one step at a time/.test(await chat.locator('.assistant').last().innerText()));
  await ask('What is a backorder?', /still owe/);
  await page.getByRole('link',{name:'Purchasing',exact:true}).click();
  await chat.getByText('What is a backorder?', {exact:true}).waitFor();
  await ask('Which purchase order is this receipt linked to?', /can’t verify a saved receipt/);
  assert.equal(await chat.getByLabel('Record context').count(), 0);
  await page.getByRole('button',{name:'Sign out'}).click();
  await page.getByLabel('Owner password').waitFor();
  assert(!await page.evaluate(() => JSON.stringify(sessionStorage).includes('backorder')));
  assert.deepEqual(failures, []);
  console.log('Hosted browser guide passed. No chat requests left the browser.');
} finally {
  await browser?.close();
  server.close();
}
