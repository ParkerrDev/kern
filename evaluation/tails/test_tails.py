"""Audit the source, reference answers, transitions and recorded sessions."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

from evaluation.arguments.run import compact
from evaluation.centers.test_centers import check_reports
from evaluation.field.cases import answer
from .check import transitions
from .run import HERE, NAMES, TASK, schedule


class Tails(unittest.TestCase):
    def test_transitions(self):
        for text, next_mask, length in transitions():
            self.assertEqual(answer(TASK, text), length)
            self.assertEqual(next_mask.bit_count(), length)
            # The prefix is strictly increasing. Enumerate possible extensions
            # of every prefix length to recover all minimum ending digits.
            tails = list(text[:-1])
            digit = text[-1]
            for k in range(1, len(text)+1):
                options = []
                if k < len(text):
                    options.append(text[k-1])
                if k == 1 or text[k-2] < digit:
                    options.append(digit)
                if not options:
                    break
                tails[k-1:k] = [min(options)]
            self.assertEqual(sum(1 << int(v) for v in tails), next_mask)

    def test_proof(self):
        sys.path.insert(0, str(HERE.parents[1] / "tests"))
        try:
            from call_registers import replay_model
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            replay_model(Path(tmp), "DigitTails", {"propext": "transition"})

    def test_reports(self):
        check_reports(self, HERE, NAMES, TASK, schedule, "tails")
        self.assertEqual(compact(TASK), (HERE / "scan.kn").read_text())
        for ext in ("c", "go"):
            source = HERE.parent / "field" / "programs" / TASK / ("main."+ext)
            self.assertEqual(source.read_bytes(), (HERE / ("scan."+ext)).read_bytes())
        records = json.loads((HERE / "tails1.json").read_text())["programs"]
        for name in ("scan", "mask"):
            self.assertLessEqual(records[name+".kn"]["tokens"], records[name+".c"]["tokens"])
