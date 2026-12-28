"""CPU-only checks for the Phase 1 protocol."""
import unittest
from unittest.mock import patch

import ministral_inference as lab
from score_ministral_inference import score


class Protocol(unittest.TestCase):
    def test_bounded_verification(self):
        for arm in ('work', 'twice', 'thrice', 'structured'):
            cfg = lab.DEFAULT | lab.ARMS[arm]
            requests = []

            def generate(messages, config):
                requests.append([m['content'] for m in messages])
                return dict(answer=f'draft {len(requests)}')

            lab.trial(generate, cfg, 'question')
            self.assertEqual(len(requests), cfg['passes'])
            self.assertEqual(requests[0], [lab.STOCK['prompt'], 'question\n' + cfg['instruction']])
            for i in range(1, len(requests)):
                self.assertEqual(requests[i][:-2], requests[i-1])
                self.assertEqual(requests[i][-2], f'draft {i}')
                self.assertEqual(requests[i][-1], lab.AUDIT if i == 1 and arm == 'thrice' else lab.CHECK)

    def test_reference_values(self):
        answers = {k: a for k, _, a in lab.probes()}
        self.assertEqual(len(answers), 18)
        self.assertEqual(answers['combined'], '3780')
        self.assertEqual(answers['freight'], '1847')
        self.assertEqual(answers['lee'], 'OVER 2 7')
        self.assertEqual(answers['low'], 'UNDER 5 53')
        self.assertEqual(answers['zero'], 'OK 0 0')

    def test_only_complete_final_answers_count(self):
        path = lab.ROOT / 'twice.jsonl'
        rows = lab.ev.lines(path)
        for row, (_, _, answer) in zip(rows[1:], lab.probes(), strict=True):
            row['trace'][-1]['answer'] = answer
            row['trace'][-1]['stop'] = 'stop'
        rows[1]['trace'][-1]['stop'] = 'length'
        rows[2]['trace'][-1]['answer'] = '537\n538'
        rows[-1]['trace'][-1]['answer'] = 'UNDER 1 35'
        with patch.object(lab.ev, 'lines', return_value=rows):
            passed, metrics = score(path, 'twice')
            self.assertEqual({k for k, *_ in lab.probes()} - passed, {'sum', 'subtract', 'short'})
            self.assertEqual(metrics['truncated'], ['sum'])

    def test_paired_results(self):
        from score_ministral_inference import report
        results = {row['arm']: row for row in report(lab.ROOT)}
        self.assertEqual(results['work']['arithmetic'], 12)
        self.assertEqual(results['work']['lost'], [])
        self.assertEqual(results['twice']['lost'], ['damage', 'zero'])
        self.assertEqual(results['thrice']['numeric_only'], ['discount', 'partial', 'tax'])
        self.assertEqual(results['short']['truncated'], ['combined'])

    def test_long_context(self):
        rows = lab.ev.lines(lab.ROOT / 'context.jsonl')
        for full, limited in zip(rows[::2], rows[1::2], strict=True):
            self.assertEqual((full['context'], limited['context']), (8192, 512))
            self.assertGreater(full['input'], 512)
            self.assertEqual(full['input'], limited['input'])
            self.assertEqual(full['answer'].splitlines()[-1], str(full['total'] - full['sent']))
            self.assertEqual(limited['stop'], 'length')

    def test_drift_fails_closed(self):
        path = lab.ROOT / 'work.jsonl'
        for mutate in (
            lambda rows: rows.pop(),
            lambda rows: rows[0]['config'].update(temp=.5),
            lambda rows: rows[1].update(question='changed'),
            lambda rows: rows[1]['trace'].clear(),
            lambda rows: rows[1]['trace'][0].update(seconds=-1),
        ):
            rows = lab.ev.lines(path)
            mutate(rows)
            with patch.object(lab.ev, 'lines', return_value=rows), self.assertRaises(ValueError):
                score(path, 'work')


if __name__ == '__main__':
    unittest.main()
