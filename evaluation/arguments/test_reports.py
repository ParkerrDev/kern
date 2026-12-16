"""Reconstruct field answers, schedules, and the complete measured source set."""
from collections import Counter
import itertools
import json
from pathlib import Path
import random
import unittest

from evaluation.field.cases import NUMERIC, TASKS
from evaluation.field.run import digest, sha, source
from evaluation.field.volume import jobs
from .run import PHASES, NAMES, compact, trials
from .summary import load, samples


class Arguments(unittest.TestCase):
    def test_sessions(self):
        self.check("scan")

    def test_compact(self):
        programs = self.check("forms")
        path = Path(__file__).parents[1]/"choice"/"byteoffset1.json"
        earlier = json.loads(path.read_text())
        for task, group in programs.items():
            self.assertEqual(group["prior"], earlier["programs"][task]["metal"])
            self.assertEqual(group["prior"]["bytes"] - group["metal"]["bytes"],
                             2 if task in NUMERIC else 11)

    def test_observer(self):
        self.assertEqual(self.check("shared"), load(1, "forms")["programs"])

    def check(self, study):
        previous = None
        for session in (1, 2):
            report = load(session, study)
            if study != "scan":
                self.assertEqual(report["prior"], report["metal"])
                self.assertEqual("observer_shares_target_cpu" in report["host_observation"]["risks"],
                                 study == "shared")
            self.assertEqual(report["session"], session)
            self.assertEqual(report["host_observation"]["acceptance"], "NOT_RUN")
            programs = report["programs"]
            if previous:
                self.assertEqual(programs, previous)
            previous = programs
            tasks = list(TASKS)
            random.Random(f"argv/{session}").shuffle(tasks)
            large = {(t, i): (args, y) for t, i, _, args, y in jobs(session)}
            runs = iter(report["runs"])
            for task in tasks:
                for name in NAMES:
                    lang = {"go": "Go", "gcc": "C"}.get(name, "Metal")
                    expected = digest(source(task, lang))
                    if study != "scan" and name == "metal":
                        expected = sha(compact(task).encode())
                    self.assertEqual(programs[task][name]["source"], expected)
                if study == "scan":
                    self.assertEqual(programs[task]["metal"]["bytes"] + 4, programs[task]["prior"]["bytes"])
                for phase, block, name, _, expected in trials(session, task, large):
                    row = next(runs)
                    self.assertEqual(len(row), 11)
                    self.assertEqual(row[:4], [task, phase, block, name])
                    self.assertEqual(row[-1], expected)
                    self.assertGreater(row[4], 0)
            self.assertIsNone(next(runs, None))
            data = samples(report)
            self.assertEqual(len(data), len(PHASES)*len(TASKS)*len(NAMES))
            for (phase, _, _), points in data.items():
                self.assertEqual(set(points), set(range(PHASES[phase])))

        return previous

    def test_balance(self):
        for study, session in itertools.product(("scan", "forms", "shared"), (1, 2)):
            orders = {}
            for task, phase, block, name, *_ in load(session, study)["runs"]:
                if block >= 0:
                    orders.setdefault((task, phase, block//4), [[] for _ in NAMES])[block%4].append(name)
            for group in orders.values():
                for column in zip(*group, strict=True):
                    self.assertCountEqual(column, NAMES)
                edges = Counter(edge for row in group for edge in itertools.pairwise(row))
                self.assertEqual(edges, Counter(itertools.permutations(NAMES, 2)))
