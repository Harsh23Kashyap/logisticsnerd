"""Recompute the Phase 4.1 report from locked responses, without loading a model."""
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
import re
import statistics
import subprocess

from ministral_audit import OUT, FINAL, GRADERS, ev, packets, probes, sha


def calculator():
    # Independent Decimal oracle. Vary amounts, counts, and half-cent boundaries.
    cases = []
    for n in range(1, 51):
        cents = 227*n + 9
        price = Decimal(cents) / 100
        due = int((Decimal(cents) * Decimal('0.875')).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        first = (cents*3 + 5) // 10
        cases.extend([
            (f'{n*9+2} received, {n+1} damaged, {3*n} reserved', f'= {5*n+1} available.'),
            (f'Ordered {13*n}, shipped {5*n} and shipped {n+2} more', f'= {7*n-2} outstanding.'),
            (f'12.5% off USD {price:.2f}', f'= USD {Decimal(due)/100:.2f} payable'),
            (f'Split USD {price:.2f} freight by weight 3:7',
             f'USD {Decimal(first)/100:.2f}, USD {Decimal(cents-first)/100:.2f}.'),
        ])
    script = """
        import {calculationReply} from './server/guide-calculations.mjs';
        import {readFileSync} from 'node:fs';
        console.log(JSON.stringify(JSON.parse(readFileSync(0,'utf8')).map(calculationReply)));
    """
    answers = json.loads(subprocess.check_output(['node', '--input-type=module', '-e', script],
                         cwd=Path(__file__).resolve().parents[1], text=True,
                         input=json.dumps([q for q, _ in cases])))
    failures = [q for (q, expected), row in zip(cases, answers, strict=True)
                if not row or not row['checked'] or expected not in row['answer']]
    return dict(total=len(cases), failures=failures)


def reasoning():
    arms = {'direct': [], 'work': []}
    for i, ((question, expected), row) in enumerate(zip(probes(), ev.lines(OUT/'reasoning.jsonl'), strict=True), 1):
        if (row['question'], row['expected']) != (question, expected):
            raise ValueError('Changed inference probe')
        for arm in arms:
            response = row[arm]
            if response['stop'] == 'stop' and response['answer'].strip().splitlines()[-1] == str(expected):
                arms[arm].append(i)
    return arms


def review():
    blind = packets(OUT)
    grades = {}
    for model, digest in GRADERS.items():
        rows = ev.lines(OUT/(model.split(':')[0] + '.jsonl'))
        if len(rows) != len(blind) or {row['packet'] for row in rows} != blind.keys():
            raise ValueError('Missing, duplicate or changed packet')
        for row in rows:
            turns, origins = blind[row['packet']]
            if (row['model'], row['digest'], len(row['scores'])) != (model, digest, len(turns)):
                raise ValueError('Grader or turn mismatch')
            for name, family in origins:
                for i, score in enumerate(row['scores'], 1):
                    grades.setdefault(name, {}).setdefault(f'{family}.{i}', []).append(score)
    return grades


def report():
    dev = ev.verify()
    keys = ev.criteria(ev.read(FINAL))
    grades = review()
    audit = ev.read(OUT/'adjudication.json')
    audit['development'] = ev.read(ev.ROOT/'review.json')['scores']
    scores = {}
    for name, notes in grades.items():
        criteria = ev.criteria(dev) if name == 'development' else keys
        raw = name in ('development', 'coach')
        rows = ev.lines(ev.STOCK if name == 'development' else OUT/f'{name}.jsonl')
        if raw:
            config = rows.pop(0)
            if name == 'coach' and config != ev.lines(ev.STOCK)[0] | {'dataset':sha(FINAL)}:
                raise ValueError('Unexpected stock configuration')
        passed, disagreements, reviewed = [], [], []
        for key, row in zip(criteria, rows[:len(criteria)], strict=True):
            votes = [s.strip().lower() == 'ok' for s in notes[key]]
            if votes[0] != votes[1]:
                disagreements.append(key)
            target = criteria[key][3:]
            answer = row['answer'].strip()
            complete = answer and row.get('stop', 'stop') == 'stop' and (not target or answer == str(target[0]))
            if complete and all(votes):
                passed.append(key)
            generic = not raw and 'Are you trying to enter an order, buy or receive goods' in answer
            if not generic and complete and audit[name][key] == 'ok':
                reviewed.append(key)
        scores[name] = dict(total=len(criteria), both_ok=passed, different_ok_flags=disagreements,
                            evidence_check=reviewed)
        if not raw:
            if len(rows) != len(criteria) + 9:
                raise ValueError('Expected all supplemental turns')
            follow = {r['id']: r['answer'] for r in rows[len(criteria):]}
            times = [r['elapsedMs'] for r in rows[:len(criteria)] if r['generationMs']]
            scores[name].update(inferences=len(times), median_ms=statistics.median(times),
                restored='28 remaining' in follow['resume.1'], corrected='26 remaining' in follow['resume.2'],
                retained='26 remaining' in follow['erase.1'],
                cleared=not re.search(r'Nila|\b(?:41|28|26)\b', follow['after-clear.1']))
    base = set(scores['coach']['evidence_check'])
    for name in ('mlx', 'ollama'):
        passed = set(scores[name]['evidence_check'])
        scores[name].update(gained=sorted(passed-base), lost=sorted(base-passed))
    return dict(scores=scores, arithmetic=calculator(), inference=reasoning())


if __name__ == '__main__':
    print(json.dumps(report(), indent=2))
