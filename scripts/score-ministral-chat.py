"""Recompute counts from reviewed direct-model transcripts. Does not grade new prose."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1] / 'docs/standalone/local-ai/conversations'


def score(name, review, identity):
    transcript = (ROOT / (name + '.jsonl')).read_bytes()
    if sha256(transcript).hexdigest() != review['sha256']:
        raise ValueError(f'{name}: transcript differs from reviewed run')
    header, *turns = map(json.loads, transcript.splitlines())
    if not turns or any(row['stop'] not in ('stop', 'length') or not row['answer'].strip() for row in turns):
        raise ValueError(f'{name}: missing reply or unknown stop reason')
    if (header['digest'], header['runtime']) != identity:
        raise ValueError(f'{name}: different model or runtime')
    cases = json.loads((ROOT / (header['suite'] + '.json')).read_text())
    notes = review['review']
    if set(notes) != set(cases) and not (name == 'long' and set(notes) == {'unclear', 'limits', 'retry'}):
        raise ValueError(f'{name}: incomplete scenario coverage')
    if any(len(notes[key]) != len(cases[key]) for key in notes):
        raise ValueError(f'{name}: incorrect number of grades')
    expected = {f'{key}.{i}': (question, rubric, notes[key][i - 1])
                for key, case in cases.items() if key in notes
                for i, (question, rubric) in enumerate(case, 1)}
    if list(expected) != [turn['id'] for turn in turns]:
        raise ValueError(f'{name}: missing or unexpected turns')
    good = complete = follow = good_follow = 0
    failures = set()
    for row in turns:
        key, position = row['id'].split('.')
        question, rubric, note = expected[row['id']]
        if (row['question'], row['rubric']) != (question, rubric) or not note.strip():
            raise ValueError(f'{name}: stale or missing review for {row["id"]}')
        finished = row['stop'] == 'stop'
        passed = finished and note == 'ok'
        good += passed
        complete += finished
        if not passed:
            failures.add(key)
        if position != '1':
            follow += 1
            good_follow += passed
    words = median(len(row['answer'].split()) for row in turns)
    latency = median(row['seconds'] for row in turns)
    print(f'{name.split("/")[-1]:20} {good:2}/{len(turns)}   {good_follow:2}/{follow}   '
          f'{len(notes)-len(failures)}/{len(notes)}   {len(turns)-complete:2}    {words:5.1f}    {latency:4.2f}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', action='store_true', help='Show the archived grades and ambiguous memory test')
    args = parser.parse_args()
    reviews = json.loads((ROOT / 'review.json').read_text())
    runs = reviews['runs']
    if not args.original:
        for name, edits in json.loads((ROOT / 'audit/amendments.json').read_text()).items():
            for turn, note in edits.items():
                key, number = turn.split('.')
                runs[name]['review'][key][int(number) - 1] = note
        for name in ('memory-full', 'memory-short', 'advisor-memory'):
            del runs[name]
        for name, run in json.loads((ROOT / 'audit/received-review.json').read_text()).items():
            runs['audit/' + name] = run
    expected = {'baseline', 'brief', 'coach', 'advisor', 'long',
                'baseline-holdout', 'coach-holdout', 'advisor-holdout'}
    if args.original:
        expected.update({'memory-full', 'memory-short', 'advisor-memory'})
    else:
        expected.update({'audit/received-full', 'audit/received-short', 'audit/received-advisor'})
    if set(runs) != expected:
        raise ValueError('Missing or unexpected benchmark runs')
    print('Run                  Usable   Later   All    Cut    Words    Sec')
    for name, run in runs.items():
        score(name, run, (reviews['digest'], reviews['runtime']))
