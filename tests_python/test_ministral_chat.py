"""Check that the model only sees the conversation, never the grading notes."""
from contextlib import redirect_stdout
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import subprocess
import sys
import unittest

path = Path(__file__).resolve().parents[1] / 'scripts/benchmark-ministral-chat.py'
spec = spec_from_file_location('benchmark_ministral_chat', path)
bench = module_from_spec(spec)
spec.loader.exec_module(bench)


class ChatTest(unittest.TestCase):
    def simulate(self, *flags):
        requests = []

        def fake(endpoint, body=None):
            if endpoint == 'tags':
                return {'models': [{'name': bench.MODEL, 'digest': 'test'}]}
            if endpoint == 'version':
                return {'version': 'test'}
            self.assertEqual(endpoint, 'chat')
            self.assertNotIn('format', body)
            self.assertNotIn('tools', body)
            requests.append(deepcopy(body['messages']))
            return dict(model=bench.MODEL, done=True, done_reason='stop', eval_count=3,
                        message={'content': f'answer {len(requests)}'})

        with TemporaryDirectory() as temp:
            output = Path(temp) / 'run.jsonl'
            argv = ['bench', 'baseline', str(output), '--case', 'start', '--case', 'unclear', *flags]
            with patch.object(bench, 'request', fake), patch.object(sys, 'argv', argv), redirect_stdout(StringIO()):
                bench.main()
                with self.assertRaises(FileExistsError):
                    bench.main()
            rows = list(map(json.loads, output.read_text().splitlines()))[1:]
        self.assertEqual(len(requests), 6)
        self.assertEqual(len(requests[3]), 2)
        for row, messages in zip(rows, requests):
            self.assertEqual(messages[0], dict(role='system', content=bench.BASE))
            self.assertEqual(messages[-1], dict(role='user', content=row['question']))
            self.assertNotIn(row['rubric'], str(messages))
        return requests

    def test_full_history(self):
        transcript = self.simulate()[2]
        self.assertEqual(len(transcript), 6)
        self.assertEqual([m['content'] for m in transcript if m['role'] == 'assistant'],
                         ['answer 1', 'answer 2'])

    def test_previous_pair_only(self):
        transcript = self.simulate('--last-pair')[2]
        self.assertEqual(len(transcript), 4)
        self.assertEqual(transcript[2], dict(role='assistant', content='answer 2'))


class ReviewTest(unittest.TestCase):
    def scores(self, *flags):
        script = path.with_name('score-ministral-chat.py')
        result = subprocess.run([sys.executable, str(script), *flags], check=True, capture_output=True, text=True)
        return {row[0]: row[1:] for row in (line.split() for line in result.stdout.splitlines()[1:])}

    def test_memory_reruns_replace_ambiguous_cases(self):
        before = self.scores('--original')
        after = self.scores()
        self.assertEqual(before.keys() - after.keys(), {'memory-full', 'memory-short', 'advisor-memory'})
        self.assertEqual(after.keys() - before.keys(), {'received-full', 'received-short', 'received-advisor'})
        for scores in [before, after]:
            self.assertEqual(sum(int(v[0].split('/')[1]) for v in scores.values()), 201)
            self.assertEqual(sum(int(v[3]) for v in scores.values()), 29)
        self.assertEqual(after['received-full'][0], '6/9')
        self.assertEqual(after['received-short'][0], '5/9')
        self.assertEqual(after['received-advisor'][0], '6/9')

    def test_published_scores_match_checked_transcripts(self):
        report = path.parents[1] / 'docs/standalone/results/ministral-conversations-2026-12-13.md'
        table = [line.split('|')[1:-1] for line in report.read_text().splitlines() if line.startswith('| ')][2:]
        scores = self.scores()
        self.assertEqual(len(table), 4)
        for name, *cells in table:
            expected = scores[name.strip().lower()]
            self.assertEqual([v.strip() for v in cells[:4]], expected[:4])
            self.assertEqual(list(map(float, cells[4:])), list(map(float, expected[4:])))
