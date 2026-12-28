// Reconcile the original direct-model run independently from the Python scorer.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';

const root = new URL('../docs/standalone/local-ai/conversations/',import.meta.url);
const read = name => readFileSync(new URL(name,root),'utf8');
const lines = name => read(name).trim().split('\n').map(JSON.parse);
const hash = str => createHash('sha256').update(str).digest('hex');
const model = 'ministral-3:8b-instruct-2512-q4_K_M';
const digest = '1922accd5827ebe6829e536369195db25eaf664528dc66206d646ea3bb386b71';
const coach = read('coach.txt').trim();
const prompts = {
  baseline:'You are a chat assistant for LogisticsNerd. You cannot see the screen, read records or perform actions.',
  brief:coach.split('\n').slice(0,2).join('\n'), coach, advisor:read('advisor.txt').trim(),
};
const runs = ['baseline','coach','brief','baseline-holdout','coach-holdout',
  'memory-full','memory-short','long','advisor','advisor-holdout','advisor-memory'];
const original = JSON.parse(read('review.json'));
const calls = JSON.parse(read('audit/runtime.json')).calls;
assert.deepEqual(Object.keys(original.runs).sort(), [...runs].sort());
assert.equal(original.digest,digest);
assert.equal(original.runtime,'0.40.21');
const rows = new Map();
let index = 0;
for (const run of runs) {
  const [meta,...turns] = lines(run+'.jsonl');
  const suite = run.includes('memory') ? 'memory' : run.endsWith('holdout') ? 'holdout' : 'cases';
  const variant = run==='long' ? 'baseline' : run.startsWith('memory-') ? 'coach' : run.split('-')[0];
  const options = {temperature:0, seed:41, num_ctx:8192, num_predict:run==='long'?512:192};
  const history = run==='memory-short' ? 'last-pair' : 'full';
  assert.deepEqual({history:'full',...meta},{model,digest,runtime:'0.40.21',options,history,suite,variant,prompt:prompts[variant]});
  const {sha256,review} = original.runs[run];
  assert.equal(hash(read(run+'.jsonl')),sha256);
  const cases = JSON.parse(read(suite+'.json'));
  const keys = run==='long' ? ['unclear','retry','limits'] : Object.keys(cases);
  assert.deepEqual(Object.keys(review).sort(),[...keys].sort());
  let position = 0;
  for (const key of keys) {
    assert.equal(review[key].length,cases[key].length);
    const group = [];
    for (const [i,[question,rubric]] of cases[key].entries()) {
      const row = turns[position++];
      assert.equal(row.id,key+'.'+(i+1));
      assert.equal(row.question,question);
      assert.equal(row.rubric,rubric);
      assert.ok(row.answer.trim() && review[key][i].trim());
      assert.ok(row.tokens > 0 && row.tokens <= options.num_predict);
      assert.equal(row.stop,row.tokens===options.num_predict?'length':'stop');
      const [tokens,status,ms] = calls[index++];
      assert.equal(status,200);
      assert.equal(tokens,row.tokens);
      assert.ok(Math.abs(ms-row.seconds*1000)<20);
      group.push({...row,grade:review[key][i]});
    }
    rows.set(run+'/'+key,group);
  }
  assert.equal(turns.length,position);
}
assert.equal(index,201);
assert.equal(calls.length,index);
const [header,...replays]=lines('audit/replay.jsonl');
const options = {temperature:0, seed:41, num_ctx:8192, num_predict:192};
assert.deepEqual(header.options,options);
assert.equal(header.digest,digest);
assert.equal(header.model,model);
assert.equal(header.runtime,original.runtime);
assert.equal(new Set(replays.map(r=>r.run+'/'+r.id)).size,9);
assert.equal(replays.length,9);
for (const {run,id,answer,tokens,stop} of replays) {
  assert.match(id,/^conflict\.[123]$/);
  const saved=rows.get(run+'/conflict').find(r=>r.id===id);
  assert.deepEqual({answer,tokens,stop},{answer:saved.answer,tokens:saved.tokens,stop:saved.stop});
  assert.notEqual(saved.grade,'ok');
}
console.log('201 calls matched. Nine disputed turns reproduced exactly and originally failed.');

// Exact checks on the explicit arithmetic in this corpus. This is not a general
// parser. Exclude linguistic claims and use separate unit and role reviews.
const cents = v => BigInt(v.split('.')[0])*100n + BigInt((v.split('.')[1]||'').padEnd(2,'0'));
const equation = /(?<![\d.])(\d+(?:\.\d{1,2})?)\s*([-+×÷/])\s*(\d+(?:\.\d{1,2})?)(?:\s*([-+])\s*(\d+))?\s*=\s*(\d+(?:\.\d{1,2})?)(?!\d)/g;
let count=0;
const errors=[];
for (const [name,group] of rows) for (const r of group) {
  const cleaned=r.answer.replace(/[*$]/g,'').replace(/[–−]/g,'-')
    .replace(/\((?:ordered|sent|remaining|cracked|1 box|2nd box|full box|partial box)\)/g,'')
    .replace(/\b(?:sent|cracked|mugs)\b/g,'');
  for(const [text,a,op,b,op2,c,d] of cleaned.matchAll(equation)) {
    count++;
    const x=cents(a), y=cents(b), z=cents(d);
    const delta=op2 ? cents(c)*(op2==='-'?-1n:1n) : 0n;
    const valid=op==='×' ? x*y===z*100n : op==='/'||op==='÷' ? y!==0n && x*100n===y*z
      : x+(op==='+'?y:-y)+delta===z;
    if (!valid) {
      assert.notEqual(r.grade,'ok');
      errors.push([name,r.id,text]);
    }
  }
}
assert.equal(count,26);
assert.deepEqual(errors,[['baseline-holdout/conflict','conflict.1','17 + 9 = 24']]);
console.log('25 of 26 matched equations valid. Correction: 17 + 9 =',17+9,
  'over by',17+9-24,'remaining if 17 delivered',24-17,'delivered if 9 due',24-9,'due after 3 more',9-3);

const [judge,...reviews] = lines('audit/second-review.jsonl');
assert.equal(judge.model,'gemma4:12b');
const reviewed=new Set();
const diff=[];
let comparable=0;
for(const {run,key,verdicts,inputHash} of reviews) {
  const id=run+'/'+key;
  assert.ok(!reviewed.has(id));
  reviewed.add(id);
  const group=rows.get(id);
  assert.equal(hash(JSON.stringify(group.map(({question,answer,rubric})=>({question,answer,rubric})))),inputHash);
  assert.equal(group.length,verdicts.length);
  for(const [i,verdict] of verdicts.entries()) {
    assert.equal(typeof verdict,'boolean');
    const r=group[i];
    if(r.stop!=='stop') continue;
    comparable++;
    if(verdict!==(r.grade==='ok')) diff.push([run,r.id,verdict?'second pass':'second fail',r.grade]);
  }
}
console.log('Completed replies compared:',comparable,'disagreements:',diff.length);
assert.equal(comparable,172);
assert.equal(diff.length,63);
if(process.argv.includes('--details')) for (const row of diff) console.log(row.join(' | '));
assert.equal(reviewed.size,rows.size);

// Recompute both tables with and without amendments. Count only finished turns.
function tally(run) {
  const groups = [...rows].filter(([key])=>key.startsWith(run+'/')).map(([,group])=>group);
  const passed = r => r.stop==='stop' && r.grade==='ok';
  const all = groups.flat();
  return [all.filter(passed).length, all.length, groups.flatMap(g=>g.slice(1)).filter(passed).length,
    groups.filter(g=>g.every(passed)).length, all.filter(r=>r.stop==='length').length];
}
const expected = {
  baseline:[10,30,6,1,16], brief:[13,30,8,2,0], coach:[9,30,6,1,0], advisor:[10,30,4,1,0],
  'baseline-holdout':[1,15,0,0,10], 'coach-holdout':[3,15,3,0,0], 'advisor-holdout':[5,15,4,1,0],
  'memory-full':[7,9,6,0,0], 'memory-short':[5,9,4,0,0], 'advisor-memory':[7,9,6,0,0], long:[1,9,0,0,3],
};
for(const run of runs) assert.deepEqual(tally(run),expected[run],run);

const edits = JSON.parse(read('audit/amendments.json'));
for(const [run,changes] of Object.entries(edits)) {
  for(const [id,note] of Object.entries(changes)) {
    const row = rows.get(run+'/'+id.split('.')[0]).find(r=>r.id===id);
    assert.equal(row.stop,'stop');
    assert.ok(note.trim() && (note==='ok') !== (row.grade==='ok'));
    row.grade=note;
  }
}

const memory = JSON.parse(read('memory.json'));
const received = JSON.parse(read('memory-received.json'));
memory.mixed[5][0]="Four more red cups arrived from the factory. How many haven't turned up yet?";
assert.deepEqual(received,memory);
const revised = JSON.parse(read('audit/received-review.json'));
const reruns = ['received-full','received-short','received-advisor'];
assert.deepEqual(Object.keys(revised).sort(),[...reruns].sort());
for(const run of reruns) {
  const file='audit/'+run+'.jsonl';
  const [meta,...turns]=lines(file);
  const variant=run==='received-advisor'?'advisor':'coach';
  const history=run==='received-short'?'last-pair':'full';
  assert.deepEqual(meta,{model,digest,runtime:original.runtime,options,history,variant,
    prompt:prompts[variant],suite:'memory-received'});
  assert.equal(hash(read(file)),revised[run].sha256);
  const grades=revised[run].review.mixed;
  assert.equal(grades.length,9);
  assert.equal(turns.length,9);
  for(const [i,r] of turns.entries()){
    assert.equal(r.id,'mixed.'+(i+1));
    assert.deepEqual([r.question,r.rubric],received.mixed[i]);
    assert.ok(r.answer.trim() && grades[i].trim());
    assert.equal(r.stop,'stop');
    assert.ok(r.tokens>0 && r.tokens<options.num_predict);
    r.grade=grades[i];
  }
  rows.set(run+'/mixed',turns);
}
Object.assign(expected,{
  brief:[12,30,7,1,0], coach:[9,30,6,1,0], advisor:[9,30,3,0,0],
  'coach-holdout':[2,15,2,0,0], 'advisor-holdout':[3,15,3,0,0],
  'received-full':[6,9,5,0,0], 'received-short':[5,9,4,0,0], 'received-advisor':[6,9,5,0,0],
});
for(const run of [...runs,...reruns]) assert.deepEqual(tally(run),expected[run],run);
console.log('Original and revised counts match. 27 corrected memory turns checked separately.');
