"""Verify the conversation trial. Recompute matched counts without running MLX."""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
import re
from statistics import median

import ministral_conversation as lab


def read_run(path, report, adapted):
    def read(name):
        return list(map(json.loads, (path / (name + '.jsonl')).read_text().splitlines()))

    name = 'adapted' if adapted else 'stock'
    meta, *turns = read(name)
    assert meta['adapter'] == (report['adapter_hash'] if adapted else None)
    for key in ('prompt', 'seed', 'weights', 'mlx_lm', 'model', 'revision'):
        assert meta[key] == report[key]
    assert meta['temperature'] == 0 and meta['max_tokens'] == 192 and meta['history'] == 'full'
    assert meta['prompt'] == (lab.CASES / 'coach.txt').read_text().strip()
    expected = [(suite, f'{key}.{n}', q) for suite, groups in lab.suites().items()
                for key, group in groups.items() for n, (q, _) in enumerate(group, 1)]
    assert [(r['suite'], r['id'], r['question']) for r in turns] == expected
    assert len(turns) == 69 and len(set(row['id'] for row in turns)) == 69
    for row in turns:
        assert row['stop'] in ('stop', 'length') and 0 < row['tokens'] <= lab.BUDGET
    return {r['id']: r for r in turns}


def check_training(path):
    report = json.loads((path / 'training.json').read_text())
    assert report['training'] == lab.sha(lab.DATA / 'train.json')
    assert report['config'] == lab.CONFIG and report['rate'] == lab.RATE
    assert report['seed'] == lab.SEED and report['epochs'] == lab.EPOCHS
    rows = lab.training_data()
    rng = random.Random(lab.SEED)
    schedule = [(e+1, i) for e in range(lab.EPOCHS) for i in rng.sample(range(len(rows)), len(rows))]
    assert [(s['epoch'], s['index']) for s in report['steps']] == schedule
    assert all(s['tokens'] > 0 and 0 < s['loss'] < 100 for s in report['steps'])
    if (path / 'adapter').exists():
        assert lab.sha(path / 'adapter/adapters.safetensors') == report['adapter_hash']
        assert lab.sha(path / 'adapter/adapter_config.json') == report['config_hash']
    return report


def display(runs, swaps):
    for cases in lab.suites().values():
        for key, turns in cases.items():
            for n, (_, rubric) in enumerate(turns, 1):
                idx = f'{key}.{n}'
                print(idx, rubric)
                for label, r in zip('AB', runs[::-1] if swaps[key] else runs):
                    print(label, r[idx]['answer'].replace('\n', ' / '), r[idx]['stop'] if r[idx]['stop'] != 'stop' else '')


def probe_score(answer, expected, work):
    """Also report the value when a model adds formatting or ends with an equation."""
    text = answer.strip()
    final = text.splitlines()[-1] if text else ''
    strict = (final == str(expected) and len(text.splitlines()) > 1) if work else text == str(expected)
    match = re.fullmatch(r'(?:.*= *)?(\d+)(?: cents(?: per book)?)?\.?', final.replace('*', '').strip())
    return strict, bool(match and int(match[1]) == expected)


def check_probes(path):
    for name in ['stock', 'adapted']:
        chat = json.loads((path / (name + '.jsonl')).read_text().splitlines()[0])
        for mode, instruction in [('numeric', lab.DIRECT), ('work', lab.WORK)]:
            meta, *rows = map(json.loads, (path / (name + '-' + mode + '.jsonl')).read_text().splitlines())
            assert meta == dict(chat, history='none')
            exact, values = Counter(), Counter()
            for (key, q, expected), row in zip(lab.probes(), rows, strict=True):
                assert row['id'] == key and row['question'] == q + instruction
                strict, value = probe_score(row['answer'], expected, mode == 'work')
                group = key.split('.')[0]
                exact[group] += strict
                values[group] += value
                if not value:
                    print(name, mode, key, expected, repr(row['answer']))
            print(name, mode, 'strict', exact.total(), '/24', dict(exact),
                  'final values', values.total(), '/24', dict(values))


def score(path, runs):
    review = json.loads((path / 'review.json').read_text())
    for name, digest in review['hashes'].items():
        assert lab.sha(path / name) == digest
    assert set(review['hashes']) == {'training.json', 'stock.jsonl', 'adapted.jsonl',
                                    'stock-numeric.jsonl', 'adapted-numeric.jsonl', 'train.json',
                                    'transfer.json', 'stock-work.jsonl', 'adapted-work.jsonl'}
    assert review['order'] == ['stock', 'adapted']
    assert set(review['scores']) == set(runs[0])
    for suite in [*lab.suites(), 'audited']:
        counts = Counter()
        for idx, row in runs[0].items():
            if (row['suite'] == 'transfer' if suite == 'audited' else row['suite'] != suite):
                continue
            notes = review['scores'][idx]
            assert len(notes) == 2 and all(isinstance(v, str) and v.strip() for v in notes)
            pair = tuple(int(note == 'ok' and run[idx]['stop'] == 'stop')
                         for run, note in zip(runs, notes))
            counts[pair] += 1
            if suite != 'audited' and pair == (1, 0):
                reason = notes[1] if notes[1] != 'ok' else 'truncated'
                print('regression', suite, idx, reason)
        print(suite, counts.total(), 'stock', counts[1, 1]+counts[1, 0],
              'adapted', counts[1, 1]+counts[0, 1], 'gained', counts[0, 1], 'lost', counts[1, 0])
    for i, name in enumerate(['stock', 'adapted']):
        rows = [row for row in runs[i].values() if row['suite'] != 'transfer']
        failed = {r['id'].split('.')[0] for r in rows if r['stop'] != 'stop'
                  or review['scores'][r['id']][i] != 'ok'}
        print(name, 'audited clean', 16-len(failed), 'truncated', sum(r['stop'] != 'stop' for r in rows),
              'median words', median(len(r['answer'].split()) for r in rows),
              'seconds', median(r['seconds'] for r in rows))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without -O to enable verification')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', nargs='?', type=Path, default=lab.DATA)
    parser.add_argument('--blind', type=Path, help='Save the randomized side assignments here and print review pairs')
    args = parser.parse_args()
    report = check_training(args.path)
    runs = [read_run(args.path, report, adapted) for adapted in [False, True]]
    if args.blind:
        swaps = {key: random.SystemRandom().randrange(2) for groups in lab.suites().values() for key in groups}
        with args.blind.open('x') as f:
            json.dump(swaps, f)
        display(runs, swaps)
    else:
        check_probes(args.path)
        score(args.path, runs)
