"""Recheck the source hashes, center order, balanced execution and exact replies."""
from itertools import pairwise, permutations
import json
import unittest

import tiktoken

from evaluation.field.run import digest, example
from evaluation.field.volume import jobs
from .run import HERE, NAMES, TASK, schedule


class Centers(unittest.TestCase):
    def test_starts(self):
        for n in range(257):
            divided = [(k//2-1, (k+1)//2) for k in range(2*n)]
            stepped = []
            i = j = 1
            while j < n:
                stepped.append((i-1, j))
                i, j = j, i+1
            self.assertEqual(stepped, [(l, r) for l, r in divided if l >= 0 and r < n])
            self.assertEqual(stepped, [(l, r) for l in range(n) for r in (l+1, l+2) if r < n])

    def test_reports(self):
        check_reports(self, HERE, NAMES, TASK, schedule, "centers")


def check_reports(self, here, names, target, order, stem):
    enc = tiktoken.get_encoding("o200k_base")
    previous = None
    for session in (1, 2):
        report = json.loads((here / f"{stem}{session}.json").read_text())
        self.assertEqual(report["session"], session)
        self.assertEqual(report["encoding"], enc.name)
        self.assertEqual(report["host_observation"]["acceptance"], "NOT_RUN")
        programs = report["programs"]
        if previous:
            self.assertEqual(previous, programs)
        previous = programs
        self.assertEqual(set(programs), set(names))
        for name, record in programs.items():
            path = here / name
            self.assertEqual(digest(path), record["source"])
            self.assertEqual(len(enc.encode(path.read_text())), record["tokens"])
        expected = []
        for task, block, _, args, y in jobs(session):
            if task != target:
                continue
            for size, value in ((256, example(task, "Batch", block, session)[1]), (len(args), y)):
                for name in order(session, size, block):
                    expected.append((size, block, name, value))
        self.assertEqual(len(expected), 156)
        self.assertEqual([(*r[:3], r[-1]) for r in report["runs"]], expected)
        self.assertTrue(all(len(r) == 10 and r[3] > 0 for r in report["runs"]))
        for size in (256, 4096):
            for start in (0, 6):
                orders = [order(session, size, k) for k in range(start, start+6)]
                for position in zip(*orders, strict=True):
                    self.assertCountEqual(position, names)
                self.assertCountEqual([p for row in orders for p in pairwise(row)], permutations(names, 2))
