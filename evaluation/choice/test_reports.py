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

    def test_remainders(self):
        from evaluation.arguments.summary import load

        programs = self.check("remainder", CONTROLS)
        changed = set()
        for task, record in load(1)["programs"].items():
            prior = programs[task]["prior"]
            self.assertEqual(prior["artifact"], record["metal"]["artifact"])
            current = programs[task]["metal"]
            if current != prior:
                changed.add(task)
                self.assertLess(current["bytes"], prior["bytes"])
        self.assertEqual(changed, {"decode", "fibonacci", "luhn", "modpower", "reverse"})

    def test_byte_offsets(self):
        programs = self.check("byteoffset", CONTROLS)
        prior = json.loads(Path(__file__).with_name("remainder1.json").read_text())
        for task, record in programs.items():
            self.assertEqual(record["prior"], prior["programs"][task]["metal"])
        changes = {t: p["prior"]["bytes"] - p["metal"]["bytes"]
                   for t, p in programs.items() if p["prior"] != p["metal"]}
        self.assertEqual(changes, dict(balanced=11, clock_time=12, equilibrium=17,
                                       luhn=6, maxsum=11, window=17))

    def test_index_offsets(self):
        programs = self.check("index", CONTROLS)
        prior = json.loads(Path(__file__).with_name("byteoffset1.json").read_text())
        for task, record in programs.items():
            self.assertEqual(record["prior"], prior["programs"][task]["metal"])
        changes = {t: p["prior"]["bytes"] - p["metal"]["bytes"]
                   for t, p in programs.items() if p["prior"] != p["metal"]}
        self.assertEqual(changes, dict(coins=30, edit=12, window=6))

    def test_entry_bounds(self):
        programs = self.check("entry", CONTROLS)
        prior = json.loads(Path(__file__).with_name("index1.json").read_text())
        for task, record in programs.items():
            self.assertEqual(record["prior"], prior["programs"][task]["metal"])
        changes = {t: p["prior"]["bytes"] - p["metal"]["bytes"]
                   for t, p in programs.items() if p["prior"] != p["metal"]}
        self.assertEqual(changes, dict(balanced=6, edit=13, lis=6, maxsum=6,
                                       nonadjacent=6, rise=6, window=6))

    def test_zero_mask(self):
        programs = self.check("zero", CONTROLS)
        prior = json.loads(Path(__file__).with_name("entry1.json").read_text())
        for task, record in programs.items():
            self.assertEqual(record["prior"], prior["programs"][task]["metal"])
        changes = {t: p["prior"]["bytes"] - p["metal"]["bytes"]
                   for t, p in programs.items() if p["prior"] != p["metal"]}
        self.assertEqual(changes, dict(collatz=17, luhn=17))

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
        return first
