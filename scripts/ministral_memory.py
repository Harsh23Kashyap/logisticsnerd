"""Replay the same conversations with full history alone and with user-only order memory."""
import argparse
import json
from pathlib import Path
import re
import subprocess
from time import perf_counter

from ministral_inference import CASES, STOCK, DEFAULT, ev, message, mlx_engine, sha

ROOT = CASES / 'order-memory'
MODULE = Path(__file__).resolve().parents[1] / 'server/order-memory.mjs'
PROMPT = ('Summarize each row in one short sentence. Incoming means you are waiting for goods '
          'from a supplier. Outgoing means you owe goods to a customer. No additional details.\n')
UNKNOWN = 'The quantity moved is unknown. Ask exactly one question about how many units moved.\n'


def conversations():
    return dict(**ev.read(CASES / 'memory-received.json'), interruption=[
        ['Ana ordered 13 white cups.', 'Retain the customer order.'],
        ['I sent five to Ana.', 'Eight remain.'],
        ['Actually six.', 'Six sent, seven remain.'],
        ["Anyway, what's a backorder?", 'Explain the unfilled portion of an order.'],
        ['How many do I still owe her?', 'Seven white cups due to Ana.'],
    ])


def contexts(questions):
    # Exercise the application reducer, not a second implementation or a gold state.
    code = """import { orderMemory, orderContext } from './server/order-memory.mjs';
        import { readFileSync } from 'node:fs';
        const questions = JSON.parse(readFileSync(0, 'utf8'));
        import { deepStrictEqual } from 'node:assert';
        import { memoryStore } from './server/guide-memory.mjs';
        const store = memoryStore({ LOGISTICS_API_TOKEN: 'fixture' }, 'demo', '/business.html');
        let saved = null;
        console.log(JSON.stringify(questions.map((question, i) => {
            const ledger = store.read(saved);
            const state = orderMemory([question], ledger);
            deepStrictEqual(state, orderMemory(questions.slice(0, i + 1)));
            saved = store.write(ledger);
            return state?.tasks ? orderContext(state.tasks) : null;
        })));"""
    return json.loads(subprocess.check_output(['node', '--input-type=module', '-e', code],
                      input=json.dumps(questions), text=True, cwd=MODULE.parents[1]))


def cases():
    for name, turns in conversations().items():
        questions = [q for q, _ in turns]
        for i, (q, state) in enumerate(zip(questions, contexts(questions), strict=True), 1):
            yield f'{name}.{i}', q, state


def run(path):
    ev.verify()
    generate = mlx_engine()
    with path.open('x') as out:
        def save(row):
            print(json.dumps(row, ensure_ascii=False), file=out, flush=True)
        save(dict(stock=sha(ev.STOCK), reducer=sha(MODULE), instruction=PROMPT, unknown=UNKNOWN))
        for mode in ('history', 'memory'):
            history = []
            for key, q, state in cases():
                if key.endswith('.1'):
                    history = []
                history.append(message('user', q))
                facts = state if mode == 'memory' else None
                context = history if mode == 'history' else [message('user', q)]
                if facts:
                    instruction = UNKNOWN if facts[0]['outstanding'] is None else PROMPT
                    goods = [dict(item=t['item'], quantity=t['outstanding'], **(
                        {'incoming_from_supplier': t['sender']} if t['recipient'] == 'you'
                        else {'outgoing_to_customer': t['recipient']})) for t in facts]
                    context = [message('user', instruction + json.dumps(goods))]
                start = perf_counter()
                row = generate([message('system', STOCK['prompt']), *context], DEFAULT)
                save(dict(mode=mode, id=key, question=q, state=facts, **row, seconds=round(perf_counter()-start, 3)))
                history.append(message('assistant', row['answer']))
            print(mode, flush=True)


# Only turns with a known balance. The generator never receives these references.
BALANCES = {
    'mixed.1': [15], 'mixed.2': [8], 'mixed.3': [7], 'mixed.6': [11],
    'mixed.7': [7], 'mixed.8': [12], 'mixed.9': [12, 7],
    'interruption.2': [8], 'interruption.3': [7], 'interruption.5': [7],
}


def check(path):
    ev.verify()
    reducer = sha(MODULE)
    if path.resolve() == (ROOT / 'paired.jsonl').resolve():
        # The Phase 2 archive predates persistence. Verify its original digest,
        # then independently regenerate every state with the current reducer.
        reducer = 'cda00ee08ab4b9bc0a49795ff1b7292444c294e44531c4945140ad33ed17eee7'
        for name, digest in ev.read(ROOT / 'checksums.json').items():
            if sha(ROOT / name) != digest:
                raise ValueError(f'Archive changed: {name}')
    baseline = {r['id']: r for r in ev.lines(CASES / 'tuning/stock.jsonl')[1:] if r['suite'] == 'memory'}
    header, *rows = ev.lines(path)
    if header != dict(stock=sha(ev.STOCK), reducer=reducer, instruction=PROMPT, unknown=UNKNOWN):
        raise ValueError('Model, memory or instruction changed')
    expected = [(mode, key, q, state if mode == 'memory' else None)
                for mode in ('history', 'memory') for key, q, state in cases()]
    hits = {'history': set(), 'memory': set()}
    for row, (mode, key, q, state) in zip(rows, expected, strict=True):
        if (row['mode'], row['id'], row['question'], row['state']) != (mode, key, q, state):
            raise ValueError(f'Mismatched turn: {key}')
        if mode == 'history' and key in baseline:
            if any(row[k] != baseline[key][k] for k in ('answer', 'stop', 'tokens')):
                raise ValueError(f'Frozen baseline drift: {key}')
        if key in BALANCES:
            if mode == 'memory' and [t['outstanding'] for t in state] != BALANCES[key]:
                raise ValueError(f'Incorrect memory: {key}')
            values = set(map(int, re.findall(r'\b[0-9]+\b', row['answer'])))
            if row['stop'] == 'stop' and values.issuperset(BALANCES[key]):
                hits[mode].add(key)
    before, after = hits.values()
    print(json.dumps(dict(metric='balance numbers present', turns=len(BALANCES), history=len(before),
                          memory=len(after), gains=sorted(after-before), losses=sorted(before-after))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path, nargs='?')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.check:
        check(args.path or ROOT / 'paired.jsonl')
    elif args.path:
        run(args.path)
        check(args.path)
    else:
        parser.error('Provide a new output file or use --check')
