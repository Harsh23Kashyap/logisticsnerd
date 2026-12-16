import unittest
from unittest.mock import patch

import check_ministral_audit as checks
from ministral_audit import ev, OUT, packets, sha


class AuditTests(unittest.TestCase):
    def test_frozen_results(self):
        self.assertEqual(checks.report(), ev.read(OUT/'report.json'))
        for line in (OUT/'SHA256SUMS').read_text().splitlines():
            digest, file = line.split('  ')
            self.assertEqual(sha(OUT/file), digest, file)

    def test_packets_exclude_model_metadata(self):
        for turns, _ in packets(OUT).values():
            for turn in turns:
                self.assertEqual(set(turn), {'question', 'answer', 'criterion'})

    def test_incomplete_grade_rejected(self):
        read = ev.lines

        def missing(path):
            rows = read(path)
            return rows[:-1] if path.name == 'gemma4.jsonl' else rows

        with patch.object(ev, 'lines', missing), self.assertRaisesRegex(ValueError, 'Missing'):
            checks.review()
