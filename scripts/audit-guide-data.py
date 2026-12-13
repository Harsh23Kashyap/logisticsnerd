"""Verify the current guides and the frozen benchmark against their respective sources."""
from collections import defaultdict
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'docs/standalone/local-ai'


def require(valid, message):
    if not valid:
        raise ValueError(message)


def unique_object(pairs):
    require(len(pairs) == len(dict(pairs)), 'Duplicate JSON field')
    return dict(pairs)


def load(name):
    return json.loads((DATA / name).read_bytes(), object_pairs_hook=unique_object)


@cache
def source(path, revision):
    require(not Path(path).is_absolute() and '..' not in Path(path).parts, path)
    if revision:
        return subprocess.check_output(['git', 'show', f'{revision}:{path}'], cwd=ROOT)
    return (ROOT / path).read_bytes()


def guides(name, revision=None):
    articles = load(name)['articles']
    ids = {a['id'] for a in articles}
    require(len(ids) == len(articles), name + ' duplicate ID')
    count = 0
    for row in articles:
        key = row['id']
        require(set(row['related']) <= ids and key not in row['related'], key + ' related')
        require(row['sourceRefs'] and row['steps'] and row['summary'].strip(), key)
        for ref in row['sourceRefs']:
            require(ref['contains'] and ref['contains'].encode() in source(ref['path'], revision),
                    f"{name} {key} stale source {ref}")
            count += 1
    print(name, len(ids), 'articles,', count, 'source anchors')
    return ids


def audit():
    current = load('active-manifest.json')
    for name, digest in current['sha256'].items():
        require(sha256((DATA / name).read_bytes()).hexdigest() == digest, 'Content changed: ' + name)
    guides(current['workspace'])
    lessons = load(current['education'])['topics']
    require(len({t['id'] for t in lessons}) == len(lessons), 'Duplicate lesson')
    manifest = load('manifest.json')
    revision = manifest['sourceRevision']
    for row in manifest['files']:
        path = DATA / row['path']
        require(sha256(path.read_bytes()).hexdigest() == row['sha256'], row['path'])
        data = load(row['path'])
        entries = data.get('articles') or data['cases']
        require(data['releaseId'] == manifest['releaseId'] and len(entries) == row['count'], row['path'])
    for row in manifest['sourceFiles']:
        path = row['path']
        expected = row['sha256']
        correction = current['historicalSourceCorrections'].get(path)
        if correction:
            require(expected == correction['original'] and revision == correction['revision'], path)
            expected = correction['atRevision']
            print('Historical source hash discrepancy documented for', path)
        require(sha256(source(path, revision)).hexdigest() == expected, path)
    original = guides('knowledge.json', revision)
    guides('knowledge.2.json', current['secondReleaseCheckout'])
    questions = set()
    for split in ('development', 'holdout'):
        for case in load(f'questions-{split}.json')['cases']:
            question = ' '.join(case['question'].casefold().split())
            require(question not in questions, 'Repeated question ' + case['id'])
            questions.add(question)
            require(set(case['expected']['requiredSources']) <= original, case['id'])
    for path in sorted(DATA.glob('adapter-*.jsonl')):
        ids, families = set(), defaultdict(set)
        for line in path.read_text().splitlines():
            case = json.loads(line, object_pairs_hook=unique_object)
            key = case['id']
            require(key not in ids and case['releaseId'] == manifest['releaseId'], key)
            ids.add(key)
            families[case['family']].add(case['split'])
            require(set(case['guideIds']) <= original, key)
            require(set(case.get('target', {}).get('sourceIds', [])) <= set(case['guideIds']), key)
        require(all(len(s) == 1 for s in families.values()), 'Split overlap in ' + path.name)
        print(path.name, len(ids), 'rows')


if __name__ == '__main__':
    audit()
