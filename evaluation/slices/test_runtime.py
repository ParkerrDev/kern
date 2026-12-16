"""Check binary identities, ordering and replies for the findbytes comparison."""
from itertools import pairwise, permutations
import unittest

from evaluation.field.run import example
from evaluation.field.volume import jobs
from .run import STUDIES
from .runtime import SEARCHES, order
from .runtime_summary import report
from .summary import records


class Runtime(unittest.TestCase):
    def test_artifacts(self):
        first, second = report(1), report(2)
        for key in ("programs", "encoding", "prior", "metal", "gcc", "go", "timer", "cpu", "nice"):
            self.assertEqual(first[key], second[key])
        self.assertEqual(set(first["programs"]), set(SEARCHES))
        self.assertEqual(first["metal"], "122209b5503b57b00ff5cbb789e08c45c318568945256b79ffb7b7e718432672")
        for study, builds in first["programs"].items():
            original = records(study, 1)
            self.assertEqual(first["prior"], original["metal"])
            form = STUDIES[study][1]
            for label, ext in (("prior", "kn"), ("gcc", "c"), ("go", "go")):
                self.assertEqual(builds[label], original["programs"][form+"."+ext])
            for key in ("source", "tokens"):
                self.assertEqual(builds["metal"][key], builds["prior"][key])
            self.assertEqual(builds["metal"]["bytes"], builds["prior"]["bytes"]+56)
            self.assertNotEqual(builds["metal"]["artifact"], builds["prior"]["artifact"])

    def test_blocks(self):
        targets = {STUDIES[s][0]: s for s in SEARCHES}
        for session in (1, 2):
            data = report(session)
            self.assertEqual(data["session"], session)
            self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
            expected = []
            for task, block, _, args, reply in jobs(session):
                if task in targets:
                    study = targets[task]
                    batch = example(task, "Batch", block, session)[1]
                    for size, value in ((256, batch), (len(args), reply)):
                        for label in order(session, study, size, block):
                            expected.append((study, size, block, label, value))
            self.assertEqual(len(expected), 416)
            self.assertEqual([(*r[:4], r[-1]) for r in data["runs"]], expected)
            self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in data["runs"]))
            for study, names in data["programs"].items():
                for size in (256, 4096):
                    for start in (0, 4, 8):
                        cycle = [order(session, study, size, k) for k in range(start, start+4)]
                        for position in zip(*cycle, strict=True):
                            self.assertCountEqual(position, names)
                        neighbors = [p for row in cycle for p in pairwise(row)]
                        self.assertCountEqual(neighbors, permutations(names, 2))
