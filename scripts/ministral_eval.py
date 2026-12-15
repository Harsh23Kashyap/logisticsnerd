"""Verify the Phase 0 archive, replay stock or compare a reviewed development run."""
import argparse
import json
import re
from pathlib import Path

import ministral_conversation as lab
from score_ministral_adapter import probe_score

ROOT = lab.CASES / 'evaluation'
STOCK = ROOT / 'stock.jsonl'
DATA = ROOT / 'development.json'
SPLITS = ('development', 'validation', 'final')


def read(path):
    return json.loads(path.read_text())


def lines(path):
    return list(map(json.loads, path.read_text().splitlines()))


def archived_questions():
    for turns in lab.training_data():
        yield from (q for q, _ in turns)
    for suite in lab.suites().values():
        for turns in suite.values():
            yield from (q for q, _ in turns)
    yield from (q for _, q, _ in lab.probes())
    folder = lab.CASES.parent
    for path in folder.glob('adapter-*.jsonl'):
        yield from (row['question'] for row in lines(path))
    for name in ('questions-development', 'questions-holdout', 'ministral-development-v2'):
        yield from (row['question'] for row in read(folder / f'{name}.json')['cases'])
    for row in read(folder / 'ministral-augmentation-pairs.json'):
        yield row['question']
        yield row['paraphrase']


def words(text):
    return set(re.findall(r'[a-z]+|#', re.sub(r'\d+(?:\.\d+)?', '#', text.casefold())))


def check_splits(splits, prior):
    families = set()
    seen = [(words(q), 'archive') for q in prior]
    for split, groups in splits.items():
        for category, cases in groups.items():
            for family, turns in cases.items():
                if not turns or family in families:
                    raise ValueError(f'Empty or repeated scenario: {family}')
                families.add(family)
                for question, rubric, *number in turns:
                    tokens = words(question)
                    if not tokens or not rubric.strip() or (number and
                            (len(number) != 1 or type(number[0]) is not int)):
                        raise ValueError(f'Invalid rubric: {family}')
                    for other, source in seen:
                        if source != split and len(tokens & other) >= .8 * len(tokens | other):
                            raise ValueError(f'Possible leakage: {family} vs {source}')
                    seen.append((tokens, split))


def verify():
    frozen = read(ROOT / 'freeze.json')
    if len(frozen) != 44:
        raise ValueError('Incomplete Phase 0 archive')
    for name, digest in frozen.items():
        if lab.sha(lab.CASES / name) != digest:
            raise ValueError(f'Frozen evidence changed: {name}')
    splits = {name: read(ROOT / f'{name}.json') for name in SPLITS}
    check_splits(splits, archived_questions())
    return splits['development']


def load_stock(config):
    import os
    from importlib.metadata import version
    import mlx.core as mx
    from mlx_lm import load

    if os.getenv('HF_HUB_OFFLINE') != '1' or version('mlx-lm') != config['mlx_lm']:
        raise RuntimeError('Use the pinned offline environment')
    for name, digest in (config['weights'] | config['tokenizer']).items():
        if lab.sha(lab.MODEL / name) != digest:
            raise ValueError(f'Changed model file: {name}')
    mx.random.seed(config['seed'])
    return load(str(lab.MODEL), tokenizer_config={'trust_remote_code': False, 'local_files_only': True})


def run(groups, output):
    config = lines(STOCK)[0]
    model, tokenizer = load_stock(config)
    questions = {category: {key: [(q, None) for q, *_ in turns] for key, turns in cases.items()}
                 for category, cases in groups.items()}
    meta = {k: config[k] for k in ('weights', 'tokenizer', 'model', 'revision', 'seed', 'mlx_lm', 'adapter')}
    lab.evaluate(model, tokenizer, (lab.CASES / 'coach.txt').read_text().strip(), output,
                 dict(meta, dataset=lab.sha(DATA)), questions)


def criteria(groups):
    return {f'{family}.{i}': (category, *turn)
            for category, cases in groups.items() for family, turns in cases.items()
            for i, turn in enumerate(turns, 1)}


def transcript(path, keys, change=None):
    config, *rows = lines(path)
    stock = lines(STOCK)[0]
    delta = {k for k in stock if config.get(k) != stock[k]}
    if config.keys() != stock.keys() or delta != ({change} if change else set()):
        raise ValueError(f'Unexpected configuration changes: {sorted(delta)}')
    if config['dataset'] != lab.sha(DATA):
        raise ValueError('Wrong development revision')
    for (idx, (category, question, *_)), row in zip(keys.items(), rows, strict=True):
        if (row['id'], row['suite'], row['question']) != (idx, category, question):
            raise ValueError(f'Mismatched turn: {idx}')
        if (row['stop'] not in ('stop', 'length') or not isinstance(row['answer'], str)
                or not 0 < row['tokens'] <= config['max_tokens']):
            raise ValueError(f'Invalid output: {idx}')
    return {r['id']: r for r in rows}


def review(path, file, keys):
    data = read(file)
    scores = data['scores']
    if (not data['reviewer'].strip() or data['sha256'] != lab.sha(path) or scores.keys() != keys.keys()
            or not all(isinstance(note, str) and note.strip() for note in scores.values())):
        raise ValueError('Stale or incomplete review')
    return data


def assess(keys, rows, notes):
    passed, numbers = set(), {}
    for idx, (_, _, _, *expected) in keys.items():
        row = rows[idx]
        complete = row['stop'] == 'stop' and bool(row['answer'].strip())
        if expected:
            strict, value = probe_score(row['answer'], expected[0], False)
            numbers[idx] = dict(value=complete and value, exact=complete and strict)
            complete = complete and strict
        if complete and notes[idx] == 'ok':
            passed.add(idx)
    return passed, numbers


def compare(keys, path, change=None, reviews=()):
    baseline = transcript(STOCK, keys)
    rows = transcript(path, keys, change)
    original = review(STOCK, ROOT / 'review.json', keys)['scores']
    notes = original
    if reviews:
        first, second = [review(path, file, keys) for file in reviews]
        if first['reviewer'].strip().casefold() == second['reviewer'].strip().casefold():
            raise ValueError('Independent reviewers required')
        notes = first['scores']
        for idx, note in second['scores'].items():
            if (notes[idx] == 'ok') != (note == 'ok'):
                raise ValueError(f'Resolve review disagreement: {idx}')
    elif change or any(rows[i][field] != baseline[i][field] for i in keys for field in ('answer', 'stop')):
        raise ValueError('Changed outputs require two independent reviews')
    before, old_numbers = assess(keys, baseline, original)
    after, numbers = assess(keys, rows, notes)
    losses = {}
    for idx in sorted(before - after):
        reason = notes[idx] if notes[idx] != 'ok' else 'Incomplete or incorrect integer output'
        losses[idx] = dict(category=keys[idx][0], reason=reason)
    return dict(baseline=lab.sha(STOCK), candidate=lab.sha(path), change=change, turns=len(keys),
                stock=len(before), usable=len(after), gained=sorted(after - before),
                regressions=losses, stock_numeric=old_numbers, numeric=numbers,
                value_regressions=[i for i in numbers if old_numbers[i]['value'] and not numbers[i]['value']])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['check', 'run', 'packet', 'compare'])
    parser.add_argument('path', nargs='?', type=Path)
    parser.add_argument('--change', choices=['adapter', 'prompt', 'temperature', 'max_tokens', 'history'])
    parser.add_argument('--reviews', nargs=2, type=Path)
    args = parser.parse_args()
    if (args.change and args.action not in ('packet', 'compare')) or (args.reviews and args.action != 'compare'):
        parser.error('Use --change for packet or compare and --reviews for compare only')
    if (args.action == 'check') != (args.path is None):
        parser.error('Supply a transcript path for run, packet or compare only')
    groups = verify()
    keys = criteria(groups)
    if args.action == 'run':
        run(groups, args.path)
    if args.action == 'packet':
        rows = transcript(args.path, keys, args.change)
        print(json.dumps(dict(sha256=lab.sha(args.path), reviewer='', scores=dict.fromkeys(keys, ''),
                              turns=[dict(id=i, question=keys[i][1], criterion=keys[i][2],
                                          answer=r['answer'], stop=r['stop']) for i, r in rows.items()]), indent=2))
    else:
        print(json.dumps(compare(keys, args.path or STOCK, args.change, args.reviews), indent=2))


if __name__ == '__main__':
    main()
