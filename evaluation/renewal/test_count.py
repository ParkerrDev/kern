"""Verify the paired compiler study against the original scheduled inputs."""
import json
from pathlib import Path
import unittest

import tiktoken

from evaluation.arithmetic.run import FILL_NAMES, trials
from evaluation.field.run import sha
from .cases import program
from .count import TASKS
from .report import METAL
from .check import recorded

HERE = Path(__file__).parent


def read(session):
    return json.loads((HERE / f"count{session}.json").read_text())


class Count(unittest.TestCase):
    def test_blocks(self):
        first = read(1)
        for session in (1, 2):
            data = read(session)
            self.assertEqual(data["session"], session)
            self.assertEqual(data["host_observation"]["acceptance"], "NOT_RUN")
            for key in ("programs", "timer", "metal", "prior", "gcc", "go", "cpu", "nice", "encoding"):
                self.assertEqual(data[key], first[key])
            expected = [(t, p, k, name, y) for t, p, k, name, _, y
                        in trials(session, fill=True, tasks=TASKS)]
            self.assertEqual(len(expected), 1168)
            self.assertEqual([(*r[:4], r[-1]) for r in data["runs"]], expected)
            self.assertTrue(all(len(r) == 11 and r[4] > 0 for r in data["runs"]))

    def test_images(self):
        images = recorded()
        enc = tiktoken.get_encoding("o200k_base")
        first = read(1)
        self.assertEqual(first["encoding"], enc.name)
        self.assertEqual(first["prior"], METAL)
        self.assertNotEqual(first["prior"], first["metal"])
        self.assertEqual(set(first["programs"]), set(TASKS))
        for task, records in first["programs"].items():
            self.assertEqual(set(records), set(FILL_NAMES.values()))
            self.assertEqual({records["prior.kn"]["artifact"]}, images[task])
            self.assertLess(records["fast.kn"]["bytes"], records["prior.kn"]["bytes"])
            self.assertLess(records["fast.kn"]["tokens"], records["fast.c"]["tokens"])
            for name, lang in (("prior.kn", "Metal"), ("fast.kn", "Metal"),
                               ("fast.c", "C"), ("fast.go", "Go")):
                text = program(task, lang)
                self.assertEqual(records[name]["source"], sha(text.encode()))
                self.assertEqual(records[name]["tokens"], len(enc.encode(text)))
