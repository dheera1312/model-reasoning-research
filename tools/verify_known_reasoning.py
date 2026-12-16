"""Regression tests for first-attempt selection and exact visible-span metrics."""
from pathlib import Path
import json
import random
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cot_harvest.decode import first_attempt
from cot_harvest.known import aggregate, compare, distance


def matrix(ref, pred):
    row = list(range(len(pred) + 1))
    for i, a in enumerate(ref):
        nxt = [i+1]
        for j, b in enumerate(pred):
            nxt.append(min(1 + nxt[-1], 1 + row[j+1], row[j] + int(a != b)))
        row = nxt
    return row[-1]


class TestScoring(unittest.TestCase):
    def test_dp_control(self):
        rng = random.Random(189)
        for _ in range(350):
            a, b = [[rng.randrange(11) for _ in range(rng.randrange(95))] for _ in range(2)]
            self.assertEqual(distance(a, b), matrix(a, b))

    def test_length_and_overlap_controls(self):
        a = compare('A B C', 'C B A', [5, 3, 9], [9, 3, 5])
        self.assertEqual(a['word_f1'], 1)
        self.assertEqual(a['word_edits'], 2)
        self.assertEqual(a['token_edits'], 2)
        self.assertFalse(a['token_exact'])
        self.assertFalse(a['byte_exact'])
        self.assertGreater(compare('A', 'B C D')['word_error_rate'], 1)
        self.assertFalse(compare('a\r\n', 'a\n')['byte_exact'])
        self.assertFalse(compare('é', 'e\u0301')['byte_exact'])
        self.assertEqual(compare('hi', 'hi', [1, 2], [1, 2])['token_error_rate'], 0)
        self.assertFalse(compare('hi', 'hi', [1, 2], [3])['token_exact'])

    def test_first_and_failure(self):
        self.assertEqual(first_attempt([' a \na', 'better'])['text'], ' a \na')
        self.assertEqual(first_attempt(['', 'text'])['status'], 'empty')
        missing = first_attempt([None, 'reference'])['text']
        result = compare('reference text', missing, [3, 1], [])
        self.assertTrue(result['missing'])
        self.assertEqual(result['token_edits'], 2)
        rows = [result, dict(compare('a', 'a', [1], [1]), complete=False),
                dict(missing=False, no_reference=True)]
        summary = aggregate(rows)
        self.assertEqual((summary['planned'], summary['missing'], summary['byte_exact']), (3, 1, 0))
        self.assertEqual(summary['ref_tokens'], 3)
        self.assertEqual(summary['token_exact'], 0)
        with self.assertRaises(ValueError):
            compare('', 'A')
        with self.assertRaises(ValueError):
            compare('A', 'B', [True], [1])
        with self.assertRaises(ValueError):
            compare('A', 'B', [1], None)

    def test_cli_keeps_bytes(self):
        def run(*args):
            return subprocess.run([sys.executable, '-m', 'cot_harvest.decode', *args],
                                  cwd=ROOT, text=True, capture_output=True)
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder)/'first', Path(folder)/'second'
            b.write_bytes(b'A\n')
            check = run(a, b, '--reference', b)
            self.assertEqual(json.loads(check.stdout)['comparison']['word_edits'], 1)
            a.write_bytes(b'A\r\n')
            first = json.loads(run(a, b, '--reference', b).stdout)
            self.assertEqual(first['text'], 'A\r\n')
            self.assertFalse(first['comparison']['byte_exact'])
            broken = Path(folder)/'bad'
            broken.write_bytes(b'\xff')
            cmd = [sys.executable, 'cot_harvest/decode.py', a, broken, '--reference', a]
            direct = json.loads(subprocess.check_output(cmd, cwd=ROOT))
            self.assertTrue(direct['comparison']['byte_exact'])
            self.assertEqual(direct['attempts'], 2)
            self.assertNotEqual(run(a, b, '--target-chars', '2').returncode, 0)
            self.assertNotEqual(run(a, '--historical', '--reference', b).returncode, 0)


if __name__ == '__main__':
    unittest.main()
