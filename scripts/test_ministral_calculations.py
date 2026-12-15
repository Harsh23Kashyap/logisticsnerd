"""Replay the original arithmetic questions through the application without a model."""
import json
from pathlib import Path
import subprocess
import unittest

from ministral_conversation import probes


class CalculationTests(unittest.TestCase):
    def test_original_questions(self):
        cases = list(probes())
        script = """
          import {readFileSync} from 'node:fs';
          import {calculationReply} from './server/guide-calculations.mjs';
          const questions = JSON.parse(readFileSync(0, 'utf8'));
          console.log(JSON.stringify(questions.map(calculationReply)));
        """
        output = subprocess.check_output(
            ['node', '--input-type=module', '-e', script], cwd=Path(__file__).resolve().parents[1],
            input=json.dumps([question for _, question, _ in cases]), text=True)
        labels = {'add':'ordered', 'balance':'outstanding', 'cents':'cents each', 'usable':'usable'}
        for (key, _, expected), reply in zip(cases, json.loads(output), strict=True):
            with self.subTest(case=key):
                self.assertTrue(reply['checked'])
                label = labels[key.split('.')[0]]
                self.assertIn(f'= {expected} {label}', reply['answer'])
