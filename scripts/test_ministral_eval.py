"""Offline acceptance checks for the frozen development comparison."""
import json
from pathlib import Path
import tempfile
import unittest

import ministral_eval as ev


class Evaluation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keys = ev.criteria(ev.verify())

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'candidate.jsonl'
        self.rows = ev.lines(ev.STOCK)

    def save(self):
        self.path.write_text(''.join(json.dumps(r) + '\n' for r in self.rows))

    def reviews(self, notes):
        paths = []
        for name in ('one', 'two'):
            path = self.path.with_name(name)
            path.write_text(json.dumps(dict(reviewer=name, sha256=ev.lab.sha(self.path), scores=notes)))
            paths.append(path)
        return paths

    def test_replay(self):
        result = ev.compare(self.keys, ev.STOCK)
        self.assertEqual((result['turns'], result['usable']), (18, 9))
        self.assertFalse(result['regressions'])
        self.assertEqual(result['numeric']['storage-days.1'], dict(value=True, exact=False))
        self.assertFalse(result['numeric']['kit-capacity.1']['value'])

    def test_leakage(self):
        for family, question in [('bins', 'Entirely different wording'), ('new', 'Move 82 boxes today!')]:
            with self.assertRaises(ValueError):
                ev.check_splits({'development': {'inventory': {'bins': [['Move 3 boxes today', 'ok']]}},
                                 'final': {'inventory': {family: [[question, 'ok']]}}}, [])

    def test_wrong_conditions_or_missing_turn(self):
        self.rows[0]['seed'] += 1
        self.save()
        with self.assertRaisesRegex(ValueError, 'configuration'):
            ev.compare(self.keys, self.path)
        self.rows[0]['seed'] -= 1
        self.rows.pop()
        self.save()
        with self.assertRaises(ValueError):
            ev.compare(self.keys, self.path)

    def test_equal_total_can_hide_regression(self):
        self.rows[0]['temperature'] = .1
        self.rows[1]['answer'] = 'Throw it away.'
        self.rows[2]['answer'] = 'Cross-docking reduces storage time.'
        self.save()
        notes = ev.read(ev.ROOT / 'review.json')['scores']
        notes.update({'bin-labels.1': 'Discards goods', 'cross-dock.1': 'ok'})
        reviews = self.reviews(notes)
        result = ev.compare(self.keys, self.path, 'temperature', reviews)
        self.assertEqual(result['stock'], result['usable'])
        self.assertEqual(result['gained'], ['cross-dock.1'])
        self.assertEqual(list(result['regressions']), ['bin-labels.1'])
        self.rows[1]['answer'] = 'Changed after grading'
        self.save()
        with self.assertRaisesRegex(ValueError, 'Stale'):
            ev.compare(self.keys, self.path, 'temperature', reviews)

    def test_review_gate_and_numeric_override(self):
        for row in self.rows[1:]:
            if row['id'] == 'storage-days.1':
                row['answer'] = '1361'
        self.save()
        with self.assertRaisesRegex(ValueError, 'two independent'):
            ev.compare(self.keys, self.path)
        notes = ev.read(ev.ROOT / 'review.json')['scores']
        notes['storage-days.1'] = 'ok'
        a, b = self.reviews(notes)
        with self.assertRaisesRegex(ValueError, 'Independent'):
            ev.compare(self.keys, self.path, reviews=[a, a])
        result = ev.compare(self.keys, self.path, reviews=[a, b])
        self.assertEqual(result['value_regressions'], ['storage-days.1'])
        self.assertFalse(result['gained'])
        other = ev.read(b)
        other['scores']['storage-days.1'] = 'Wrong cents'
        b.write_text(json.dumps(other))
        with self.assertRaisesRegex(ValueError, 'disagreement'):
            ev.compare(self.keys, self.path, reviews=[a, b])


if __name__ == '__main__':
    unittest.main()
