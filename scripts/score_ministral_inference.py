"""Recompute paired Phase 1 outcomes from archived stock traces without a GPU."""
import argparse
import json
import math
import re
from pathlib import Path
from statistics import median

import ministral_inference as lab
from score_ministral_adapter import probe_score


def score(path, arm):
    cfg = lab.DEFAULT | lab.ARMS[arm]
    header, *rows = lab.ev.lines(path)
    if header != dict(arm=arm, config=cfg, stock=lab.sha(lab.ev.STOCK)):
        raise ValueError(f'Configuration drift in {arm}')
    correct, exact, last_number = set(), set(), set()
    truncated, times, memory = [], [], []
    for (key, question, expected), row in zip(lab.probes(), rows, strict=True):
        trace = row['trace']
        if row['id'] != key or row['question'] != question or len(trace) != cfg['passes']:
            raise ValueError(f'Mismatched trial: {arm}/{key}')
        for stage in trace:
            if (stage['stop'] not in ('stop', 'length') or not 0 < stage['tokens'] <= cfg['budget']
                    or not math.isfinite(stage['seconds']) or stage['seconds'] <= 0
                    or stage['bytes'] <= 0 or stage['input'] <= 0 or not isinstance(stage['answer'], str)):
                raise ValueError(f'Invalid trace: {arm}/{key}')
            memory.append(stage['bytes'])
        times.append(sum(s['seconds'] for s in trace))
        if trace[-1]['stop'] != 'stop':
            truncated.append(key)
            continue
        text = trace[-1]['answer'].strip()
        final = text.splitlines()[-1] if text else ''
        if final == expected:
            exact.add(key)
        if expected.isdigit():
            # Diagnostic only. A trailing number does not establish a sound explanation.
            values = re.findall(r'[-+]?\d+(?:\.\d+)?', text.replace(',', ''))
            if values and values[-1] == expected:
                last_number.add(key)
            valid = probe_score(text, int(expected), False)[1]
        else:
            valid = final.replace('*', '').strip() == expected
        if valid:
            correct.add(key)
    return correct, dict(exact=len(exact), last_number=len(last_number),
                         numeric_only=sorted(last_number - correct), truncated=truncated,
                         median_s=round(median(times), 3), peak_MiB=round(max(memory)/2**20, 1))


def report(folder):
    lab.ev.verify()
    if folder.resolve() == lab.ROOT.resolve():
        frozen = lab.ev.read(folder / 'checksums.json')
        if set(frozen) != {f'{name}.jsonl' for name in [*lab.ARMS, 'dialogue', 'demonstrated', 'context']}:
            raise ValueError('Incomplete Phase 1 archive')
        for name, digest in frozen.items():
            if lab.sha(folder / name) != digest:
                raise ValueError(f'Changed transcript: {name}')
    results = {arm: score(folder / f'{arm}.jsonl', arm) for arm in lab.ARMS}
    arithmetic = {key for key, _, expected in lab.probes() if expected.isdigit()}
    for arm, (passed, metrics) in results.items():
        reference = {'direct': 'direct', 'work': 'direct', 'structured': 'twice', 'nucleus': 'warm'}.get(arm, 'work')
        before = results[reference][0]
        yield dict(arm=arm, arithmetic=len(passed & arithmetic), orders=len(passed - arithmetic),
                   **metrics, reference=reference, gained=sorted(passed-before), lost=sorted(before-passed),
                   lost_vs_direct=sorted(results['direct'][0]-passed))


def replay(folder, arm):
    fresh = folder / f'{arm}.jsonl'
    saved = lab.ROOT / fresh.name
    score(fresh, arm)
    for before, after in zip(lab.ev.lines(saved)[1:], lab.ev.lines(fresh)[1:], strict=True):
        for a, b in zip(before['trace'], after['trace'], strict=True):
            if any(a[key] != b[key] for key in ('answer', 'stop', 'tokens', 'input')):
                raise ValueError(f"Replay changed: {arm}/{before['id']}")
    return dict(arm=arm, replay='matched', sha256=lab.sha(fresh))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, nargs='?', default=lab.ROOT)
    parser.add_argument('--replay', choices=lab.ARMS)
    args = parser.parse_args()
    if args.replay:
        if args.folder.resolve() == lab.ROOT.resolve():
            parser.error('Provide a separate fresh replay directory')
        list(report(lab.ROOT))
        print(json.dumps(replay(args.folder, args.replay)))
    else:
        for row in report(args.folder):
            print(json.dumps(row))
