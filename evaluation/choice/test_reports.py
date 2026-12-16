"""Replay input schedules and verify the identities of both timing sessions."""
import json
from pathlib import Path
import unittest

from evaluation.field.run import digest, example, source, TASKS
from evaluation.field.volume import jobs
from .run import CONTROLS, COUNT_CONTROLS, LABELS, order


class Reports(unittest.TestCase):
    def test_records(self):
        self.check("preview", CONTROLS)

    def test_byte_counts(self):
        self.check("counts", COUNT_CONTROLS)

    def check(self, prefix, controls):
        first = None
        for session in (1, 2):
            report = json.loads(Path(__file__).with_name(f"{prefix}{session}.json").read_text())
            programs = report["programs"]
            self.assertEqual(set(programs), set(TASKS))
            self.assertEqual(report["session"], session)
            self.assertEqual(report["host_observation"]["acceptance"], "NOT_RUN")
            if first:
                self.assertEqual(first, programs)
            first = programs
            for task, paths in programs.items():
                changed = paths["prior"]["artifact"] != paths["metal"]["artifact"]
                self.assertEqual(set(paths), set(LABELS if changed or task in controls else LABELS[:2]))
                for name, record in paths.items():
                    lang = {"gcc": "C", "pomar": "Pomarlang"}.get(name, "Metal")
                    self.assertEqual(digest(source(task, lang)), record["source"])
                    self.assertGreater(record["bytes"], 0)
            expected = []
            for task, block, _, args, reply in jobs(session):
                if "gcc" not in programs[task]:
                    continue
                for size, answer in ((256, example(task, "Batch", block, session)[1]), (len(args), reply)):
                    for label in order(session, task, size, block):
                        expected.append((task, size, block, label, answer))
            self.assertEqual(expected, [(*row[:4], row[-1]) for row in report["runs"]])
            self.assertTrue(all(len(row) == 11 and row[4] > 0 for row in report["runs"]))
