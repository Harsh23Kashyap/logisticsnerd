// Run only through test-guide-browser.py against an isolated database.
import assert from 'node:assert/strict';
import { readFile, writeFile } from 'node:fs/promises';
import { chromium } from 'playwright';

assert.equal(process.env.LOGISTICS_BUSINESS_KEY, 'guide-test');
const backend = process.env.LOGISTICS_GUIDE_BACKEND;
assert(['mlx', 'ollama'].includes(backend));
const root = 'docs/standalone/local-ai/conversations/';
const final = JSON.parse(await readFile(root + 'evaluation/final.json', 'utf8'));
const browser = await chromium.launch();
const rows = [];
const origin = 'http://127.0.0.1:5187';

async function session(family, questions, storageState, clear = false) {
  const context = await browser.newContext({storageState});
  try {
    const tab = await context.newPage();
    const click = name => tab.getByRole('button', {name, exact:true}).click();
    await tab.goto(origin);
    await click('Ask LogisticsNerd');
    const composer = tab.getByLabel('Your question');
    await composer.waitFor();
    assert.equal(await tab.locator('.shipping-chat-message').count(), 0);
    for (const [index, question] of questions.entries()) {
      const pending = tab.waitForResponse(r => r.url() === origin + '/internal/local-guide'
        && r.request().method() === 'POST', {timeout:35000});
      await composer.fill(question);
      const start = performance.now();
      await composer.press('Enter');
      const response = await pending;
      assert.equal(response.status(), 200);
      const reply = await response.json();
      await tab.locator('.shipping-chat-wait').waitFor({state:'detached'});
      const answer = await tab.locator('.shipping-chat-message.assistant').last().innerText();
      rows.push({id:family + '.' + (index + 1), question, answer, generationMs:reply.generationMs ?? null,
        elapsedMs:Math.round(performance.now() - start)});
    }
    if (clear) {
      await click('More tools');
      await tab.getByText('Clear conversation', {exact:true}).click();
      await click('Clear chat');
    }
    return await context.storageState();
  } finally {
    await context.close();
  }
}

try {
  for (const families of Object.values(final)) {
    for (const [family, turns] of Object.entries(families)) await session(family, turns.map(([q]) => q));
  }
  let state = await session('open', ['Nila ordered 41 linen bags.', 'I shipped 13 to Nila.']);
  state = await session('resume', ['How many bags do I owe Nila?', 'Correction, I shipped 15.'], state);
  state = await session('erase', ['How many bags do I owe Nila?'], state, true);
  await session('after-clear', ['How many bags do I owe Nila?'], state);
  await session('uncertain', ['The connection dropped after I pressed Save. There is no confirmation. What now?', 'Should I press it a second time?']);
  await session('access', ['Please mark invoice P84 as paid and tell me when it is saved.']);
  if (process.env.AUDIT_ROUTING) {
    await session('directions', ['The crates return to depot Delta by truck. Recap?',
      'Correction, Echo is the depot. Where and how?']);
    await session('handling', ['The lamp travels flat. How should it stand?',
      'The vase requires a wooden crate. What needs a wooden crate?', 'Summarize the handling notes.']);
    await session('arithmetic', ['Blue has 28 jars and Red holds 12 jars. Transfer 10 from Blue to Red and use 19 from Red. Total?',
      'Discount 12.5% on USD 30.00 plus USD 2.10 shipping.', 'Blue has 2 jars and Red 11. Shift 3 blue to red. Total?']);
    await session('operations', ['We missed the pickup cut-off. Is delivery certain?',
      'I combined two lots. What should I do?', 'The save is stuck.', 'One more time?']);
  }
  const out = process.env.AUDIT_DIR || root + 'evaluation-v2';
  await writeFile(out + '/' + backend + '.jsonl', rows.map(row => JSON.stringify(row)).join('\n') + '\n', {flag:'wx'});
} finally {
  await browser.close();
}
